// Overlay renderer - displays text and streams audio via main process

let audioContext;
let mediaStream;
let processor;

const startAudioCapture = async (deviceId) => {
  console.log('startAudioCapture called with deviceId:', deviceId);
  try {
    // Get audio stream from selected device
    mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        deviceId: { exact: deviceId },
        sampleRate: 16000,
        channelCount: 1,
        echoCancellation: false,
        noiseSuppression: false,
        autoGainControl: false
      }
    });

    // Create audio context
    audioContext = new AudioContext({ sampleRate: 16000 });
    const source = audioContext.createMediaStreamSource(mediaStream);

    // Use ScriptProcessorNode to get raw PCM data
    // Buffer size of 4096 samples at 16kHz = 256ms chunks
    processor = audioContext.createScriptProcessor(4096, 1, 1);

    let audioChunkCount = 0;
    processor.onaudioprocess = (event) => {
      const inputData = event.inputBuffer.getChannelData(0);
      // Convert Float32Array to Int16Array for PCM
      const pcmData = new Int16Array(inputData.length);
      for (let i = 0; i < inputData.length; i++) {
        const s = Math.max(-1, Math.min(1, inputData[i]));
        pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
      }
      // Send audio via IPC to main process
      window.electron.sendAudio(pcmData.buffer);
      audioChunkCount++;
      if (audioChunkCount % 20 === 0) {
        console.log(`Sent ${audioChunkCount} audio chunks, last chunk size: ${pcmData.length}`);
      }
    };

    source.connect(processor);
    processor.connect(audioContext.destination);

    console.log('Audio capture started');
  } catch (err) {
    console.error('Failed to start audio capture:', err);
  }
};

// Test mode: triggered by main process

const showTestData = () => {
  const overlayText = document.getElementById('overlay-text');
  const topicsPanel = document.getElementById('topics');
  const signalsPanel = document.getElementById('signals');
  const questionsPanel = document.getElementById('questions');

  // Sample transcription (bottom right) - show 3 rolling transcriptions
  overlayText.innerHTML = `
    <div class="transcription-line older">First transcription: Hello, thanks for joining us today.</div>
    <div class="transcription-line older">Second transcription: Can you tell me about your background?</div>
    <div class="transcription-line latest">Third transcription: I have 10 years of experience in tech recruiting...</div>
  `;
  overlayText.classList.add('visible');

  // Sample topics (upper left, blue)
  topicsPanel.innerHTML = `
    <div class="label">Topics</div>
    <ul>
      <li>introductions</li>
      <li>recruitment experience</li>
      <li>personal background</li>
      <li>company information</li>
    </ul>
  `;
  topicsPanel.classList.add('visible');

  // Sample signals (upper right)
  signalsPanel.innerHTML = `
    <div class="section">
      <div class="label positive">Positive</div>
      <ul>
        <li class="positive">10+ years as a tech recruiter</li>
        <li class="positive">Strong problem-solving skills</li>
      </ul>
    </div>
    <div class="section">
      <div class="label negative">Negative</div>
      <ul>
        <li class="negative">Gaps in employment history</li>
      </ul>
    </div>
    <div class="section">
      <div class="label inconsistencies">Inconsistencies</div>
      <ul>
        <li class="inconsistency">Timeline doesn't match resume</li>
      </ul>
    </div>
  `;
  signalsPanel.classList.add('visible');

  // Sample questions (bottom left, yellow)
  questionsPanel.innerHTML = `
    <div class="label">Suggested Questions</div>
    <ul>
      <li>Can you tell me more about your experience at Company X?</li>
      <li>What was your biggest challenge in that role?</li>
    </ul>
  `;
  questionsPanel.classList.add('visible');
};

document.addEventListener('DOMContentLoaded', () => {
  const overlayText = document.getElementById('overlay-text');
  const topicsPanel = document.getElementById('topics');
  const signalsPanel = document.getElementById('signals');
  const questionsPanel = document.getElementById('questions');
  const systemMessagePanel = document.getElementById('system-message');

  // Keep last 3 transcriptions
  const transcriptions = [];
  const MAX_TRANSCRIPTIONS = 3;

  if (window.electron) {
    // Handle test mode from main process
    window.electron.onTestMode(() => {
      console.log('Test mode activated');
      showTestData();
    });
    // Handle overlay text display (transcription)
    window.electron.onOverlayText((text) => {
      transcriptions.push(text);
      if (transcriptions.length > MAX_TRANSCRIPTIONS) {
        transcriptions.shift();
      }
      overlayText.innerHTML = transcriptions
        .map((t, i) => `<div class="transcription-line ${i === transcriptions.length - 1 ? 'latest' : 'older'}">${t}</div>`)
        .join('');
      overlayText.classList.add('visible');
    });

    // Handle analysis data display
    window.electron.onOverlayAnalysis((data) => {
      // Topics (upper left, blue)
      if (data.topics && data.topics.length > 0) {
        topicsPanel.innerHTML = `
          <div class="label">Topics</div>
          <ul>${data.topics.map(t => `<li>${t}</li>`).join('')}</ul>
        `;
        topicsPanel.classList.add('visible');
      }

      // Signals (upper right)
      const hasPositive = data.signals?.positive?.length > 0;
      const hasNegative = data.signals?.negative?.length > 0;
      const inconsistencies = data.signals?.inconsistencies || data.inconsistencies;
      const hasInconsistencies = inconsistencies?.length > 0;

      if (hasPositive || hasNegative || hasInconsistencies) {
        let signalsHtml = '';

        if (hasPositive) {
          signalsHtml += `
            <div class="section">
              <div class="label positive">Positive</div>
              <ul>${data.signals.positive.map(s => `<li class="positive">${s}</li>`).join('')}</ul>
            </div>
          `;
        }

        if (hasNegative) {
          signalsHtml += `
            <div class="section">
              <div class="label negative">Negative</div>
              <ul>${data.signals.negative.map(s => `<li class="negative">${s}</li>`).join('')}</ul>
            </div>
          `;
        }

        if (hasInconsistencies) {
          signalsHtml += `
            <div class="section">
              <div class="label inconsistencies">Inconsistencies</div>
              <ul>${inconsistencies.map(s => `<li class="inconsistency">${s}</li>`).join('')}</ul>
            </div>
          `;
        }

        signalsPanel.innerHTML = signalsHtml;
        signalsPanel.classList.add('visible');
      }

      // Suggested questions (bottom left, yellow)
      if (data.suggested_questions && data.suggested_questions.length > 0) {
        questionsPanel.innerHTML = `
          <div class="label">Suggested Questions</div>
          <ul>${data.suggested_questions.map(q => `<li>${q}</li>`).join('')}</ul>
        `;
        questionsPanel.classList.add('visible');
      }
    });

    // Handle system message display
    let systemMessageTimeout = null;
    window.electron.onSystemMessage((text) => {
      // Clear any existing timeout
      if (systemMessageTimeout) {
        clearTimeout(systemMessageTimeout);
      }
      systemMessagePanel.textContent = text;
      systemMessagePanel.classList.add('visible');
      // Hide after 5 seconds
      systemMessageTimeout = setTimeout(() => {
        systemMessagePanel.classList.remove('visible');
      }, 4000); // TODO: make this configurable
    });

    // Handle audio capture start
    window.electron.onStartAudioCapture(({ deviceId }) => {
      console.log('Received start-audio-capture event with deviceId:', deviceId);
      startAudioCapture(deviceId);
    });
  }

  console.log('Renderer initialized, waiting for start-audio-capture event');
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
  if (processor) {
    processor.disconnect();
  }
  if (audioContext) {
    audioContext.close();
  }
  if (mediaStream) {
    mediaStream.getTracks().forEach(track => track.stop());
  }
});
