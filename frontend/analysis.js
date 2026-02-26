// Analysis page - displays initial analysis and starts interview

document.addEventListener('DOMContentLoaded', async () => {
  const starterQuestionsDiv = document.getElementById('starter-questions');
  const listenForUl = document.getElementById('listen-for');
  const notesP = document.getElementById('notes');
  const audioDeviceSelect = document.getElementById('audio-device');
  const startBtn = document.getElementById('start-btn');

  // Get analysis data from main process
  const analysisData = await window.electron.getAnalysisData();

  if (analysisData) {
    // Render starter questions
    if (analysisData.starter_questions && analysisData.starter_questions.length > 0) {
      starterQuestionsDiv.innerHTML = analysisData.starter_questions.map(q => `
        <div class="question-item">
          <div class="question">${q.question}</div>
          <div class="expected-label">Expected answer:</div>
          <div class="expected-answer">${q.expected_answer}</div>
        </div>
      `).join('');
    } else {
      starterQuestionsDiv.innerHTML = '<p style="color: #666;">No starter questions</p>';
    }

    // Render listen for
    if (analysisData.listen_for && analysisData.listen_for.length > 0) {
      listenForUl.innerHTML = analysisData.listen_for.map(item => `<li>${item}</li>`).join('');
    } else {
      listenForUl.innerHTML = '<li style="color: #666;">No items</li>';
    }

    // Render notes
    notesP.textContent = analysisData.notes || 'No notes';
  }

  // Load saved config for device selection
  const config = await window.electron.getConfig();

  // Get audio devices
  try {
    await navigator.mediaDevices.getUserMedia({ audio: true });
    const devices = await navigator.mediaDevices.enumerateDevices();
    const audioInputs = devices.filter(d => d.kind === 'audioinput');

    audioDeviceSelect.innerHTML = '';

    if (audioInputs.length === 0) {
      audioDeviceSelect.innerHTML = '<option value="">No audio devices found</option>';
    } else {
      audioInputs.forEach((device, index) => {
        const option = document.createElement('option');
        option.value = device.deviceId;
        option.textContent = device.label || `Microphone ${index + 1}`;
        if (device.deviceId === config.selectedDeviceId) {
          option.selected = true;
        }
        audioDeviceSelect.appendChild(option);
      });
      startBtn.disabled = false;
    }
  } catch (err) {
    console.error('Failed to get audio devices:', err);
    audioDeviceSelect.innerHTML = '<option value="">Microphone access denied</option>';
  }

  // Handle start button
  startBtn.addEventListener('click', () => {
    const deviceId = audioDeviceSelect.value;
    if (!deviceId) return;

    window.electron.startInterview({ deviceId });
  });
});
