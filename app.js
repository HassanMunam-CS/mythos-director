document.addEventListener('DOMContentLoaded', () => {
    const generateBtn = document.getElementById('generateBtn');
    const loadingDiv = document.getElementById('loading');
    const errorDiv = document.getElementById('error');
    const storyContainer = document.getElementById('story-container');

    // ─── Sweet, Natural Narrator Voice System ───
    let bestVoice = null;
    const speechQueue = [];
    let isSpeaking = false;
    let narrationStarted = false;

    // Preferred voices ranked by naturalness & sweetness
    const preferredVoices = [
        'Microsoft Zira',     // Sweet, clear female (Windows)
        'Google UK English Female',
        'Google US English',
        'Samantha',           // macOS sweet female voice
        'Karen',              // macOS Australian female
        'Microsoft David',    // Calm male (Windows)
        'Google UK English Male',
        'Alex',               // macOS male
    ];

    function loadVoices() {
        const voices = speechSynthesis.getVoices();
        if (!voices.length) return;

        // Try to find the best match from our preferred list
        for (const pref of preferredVoices) {
            const match = voices.find(v => v.name.includes(pref));
            if (match) {
                bestVoice = match;
                console.log(`🎙️ Selected narrator voice: ${match.name} (${match.lang})`);
                return;
            }
        }

        // Fallback: pick the first English voice available
        const englishVoice = voices.find(v => v.lang.startsWith('en'));
        if (englishVoice) {
            bestVoice = englishVoice;
            console.log(`🎙️ Fallback narrator voice: ${englishVoice.name}`);
        }
    }

    // Voices load async in some browsers
    loadVoices();
    if (speechSynthesis.onvoiceschanged !== undefined) {
        speechSynthesis.onvoiceschanged = loadVoices;
    }

    function queueNarration(text) {
        if (!('speechSynthesis' in window)) return;
        speechQueue.push(text);
        if (!isSpeaking) {
            speakNext();
        }
    }

    function speakNext() {
        if (speechQueue.length === 0) {
            isSpeaking = false;
            return;
        }

        isSpeaking = true;
        const text = speechQueue.shift();
        const utterance = new SpeechSynthesisUtterance(text);

        // Natural, sweet human-like settings
        utterance.rate = 0.92;    // Slightly slower — warm storytelling pace
        utterance.pitch = 1.05;   // Just a touch higher — sweet & pleasant
        utterance.volume = 1.0;

        if (bestVoice) {
            utterance.voice = bestVoice;
        }

        utterance.onend = () => speakNext();
        utterance.onerror = () => speakNext();

        window.speechSynthesis.speak(utterance);
    }

    // ─── Real Audio Queue (for Cloud TTS human voice) ───
    const audioQueue = [];
    let currentAudio = null;
    let isPlayingAudio = false;

    function queueAudio(dataUri) {
        audioQueue.push(dataUri);
        if (!isPlayingAudio) {
            playNextAudio();
        }
    }

    function playNextAudio() {
        if (audioQueue.length === 0) {
            isPlayingAudio = false;
            currentAudio = null;
            return;
        }
        isPlayingAudio = true;
        const src = audioQueue.shift();
        currentAudio = new Audio(src);
        currentAudio.volume = 1.0;
        currentAudio.onended = () => playNextAudio();
        currentAudio.onerror = () => playNextAudio();
        currentAudio.play().catch(() => playNextAudio());
    }

    function stopNarration() {
        // Stop browser TTS
        speechQueue.length = 0;
        isSpeaking = false;
        narrationStarted = false;
        if ('speechSynthesis' in window) {
            window.speechSynthesis.cancel();
        }
        // Stop real audio
        audioQueue.length = 0;
        isPlayingAudio = false;
        if (currentAudio) {
            currentAudio.pause();
            currentAudio = null;
        }
    }

    // ─── Main App Logic ───
    generateBtn.addEventListener('click', async () => {
        const prompt = document.getElementById('prompt').value.trim();
        const genre = document.getElementById('genre').value.trim();
        const characters = document.getElementById('characters').value.trim();

        if (!prompt) {
            showError("Please enter a story idea.");
            return;
        }

        hideError();
        showLoading(true);
        stopNarration(); // Stop any previous narration
        storyContainer.innerHTML = '';
        storyContainer.classList.remove('hidden');
        
        // Setup initial container for the stream
        const sceneCard = document.createElement('div');
        sceneCard.className = 'scene-card';
        const sceneContent = document.createElement('div');
        sceneContent.className = 'scene-content streaming-content';
        sceneCard.appendChild(sceneContent);
        storyContainer.appendChild(sceneCard);
        
        let currentTextContainer = document.createElement('p');
        currentTextContainer.className = 'scene-text';
        sceneContent.appendChild(currentTextContainer);

        try {
            const response = await fetch('/generate_story', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ prompt, genre, characters })
            });

            if (!response.ok) {
                throw new Error(`Server error: ${response.status}`);
            }
            
            showLoading(false);

            const reader = response.body.getReader();
            const decoder = new TextDecoder("utf-8");
            let buffer = "";

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                
                buffer += decoder.decode(value, { stream: true });
                const messages = buffer.split('\n\n');
                buffer = messages.pop();
                
                for (const message of messages) {
                    const lines = message.split('\n');
                    for (const line of lines) {
                        if (line.startsWith('data: ')) {
                            try {
                                const dataStr = line.substring(6);
                                if (!dataStr) continue;
                                const event = JSON.parse(dataStr);
                                
                                if (event.type === 'text') {
                                    currentTextContainer.innerHTML += escapeHtml(event.data).replace(/\n/g, '<br>');
                                    currentTextContainer.scrollIntoView({ behavior: 'smooth', block: 'end' });

                                } else if (event.type === 'narrate_audio') {
                                    // Real human voice — Cloud TTS audio clip
                                    if (!narrationStarted) {
                                        narrationStarted = true;
                                        const statusDiv = document.createElement('div');
                                        statusDiv.className = 'status-msg';
                                        statusDiv.textContent = `🎙️ Narrator is reading your story...`;
                                        sceneContent.appendChild(statusDiv);
                                        setTimeout(() => statusDiv.remove(), 5000);
                                    }
                                    queueAudio(event.data);

                                } else if (event.type === 'narrate') {
                                    // Browser TTS fallback
                                    if (!narrationStarted) {
                                        narrationStarted = true;
                                        const statusDiv = document.createElement('div');
                                        statusDiv.className = 'status-msg';
                                        statusDiv.textContent = `🎙️ Narrator is reading your story...`;
                                        sceneContent.appendChild(statusDiv);
                                        setTimeout(() => statusDiv.remove(), 5000);
                                    }
                                    queueNarration(event.data);

                                } else if (event.type === 'image') {
                                    if (!event.data) {
                                        console.warn("Received empty image data. Skipping.");
                                        continue;
                                    }
                                    const img = document.createElement('img');
                                    img.src = event.data;
                                    img.className = 'scene-image inline-media';
                                    img.alt = 'Generated scene illustration';
                                    sceneContent.appendChild(img);
                                    
                                    currentTextContainer = document.createElement('p');
                                    currentTextContainer.className = 'scene-text';
                                    sceneContent.appendChild(currentTextContainer);
                                    img.scrollIntoView({ behavior: 'smooth', block: 'end' });

                                } else if (event.type === 'video') {
                                    if (!event.data) {
                                        console.warn("Received empty video data. Skipping.");
                                        continue;
                                    }
                                    const video = document.createElement('video');
                                    video.src = event.data;
                                    video.className = 'scene-video inline-media';
                                    video.controls = true;
                                    video.autoplay = true;
                                    video.muted = true;
                                    video.loop = true;
                                    video.playsInline = true;
                                    sceneContent.appendChild(video);
                                    
                                    currentTextContainer = document.createElement('p');
                                    currentTextContainer.className = 'scene-text';
                                    sceneContent.appendChild(currentTextContainer);
                                    video.scrollIntoView({ behavior: 'smooth', block: 'end' });

                                } else if (event.type === 'status') {
                                    const statusDiv = document.createElement('div');
                                    statusDiv.className = 'status-msg';
                                    statusDiv.textContent = `✨ ${event.data}`;
                                    sceneContent.appendChild(statusDiv);
                                    setTimeout(() => statusDiv.remove(), 4000);

                                } else if (event.type === 'audio') {
                                    const audio = document.createElement('audio');
                                    audio.src = event.data;
                                    audio.controls = true;
                                    audio.className = 'audio-player final-audio';
                                    sceneContent.appendChild(audio);
                                    audio.scrollIntoView({ behavior: 'smooth', block: 'end' });

                                } else if (event.type === 'audio_fallback') {
                                    // Legacy full-story fallback (in case AI audio fails at the end)
                                    queueNarration(event.data);

                                } else if (event.type === 'error') {
                                    showError(`Error: ${event.data}`);
                                }
                            } catch (e) {
                                console.error("Error parsing event data", line, e);
                            }
                        }
                    }
                }
            }
        } catch (err) {
            showError(`Failed to generate story: ${err.message}`);
            showLoading(false);
        }
    });

    function showLoading(show) {
        if (show) loadingDiv.classList.remove('hidden');
        else loadingDiv.classList.add('hidden');
    }

    function showError(msg) {
        errorDiv.textContent = msg;
        errorDiv.classList.remove('hidden');
    }

    function hideError() {
        errorDiv.classList.add('hidden');
    }

    function escapeHtml(unsafe) {
        return unsafe.toString()
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
});
