// Control window renderer - handles stop interview button and window dragging

document.addEventListener('DOMContentLoaded', () => {
  const analyzeBtn = document.getElementById('analyze-btn');
  const stopBtn = document.getElementById('stop-btn');
  const dragHandle = document.getElementById('drag-handle');

  // Analyze button handler
  analyzeBtn.addEventListener('click', async () => {
    analyzeBtn.disabled = true;
    analyzeBtn.textContent = 'Analyzing...';

    try {
      await window.electron.analyzeNow();
    } catch (err) {
      console.error('Failed to trigger analysis:', err);
    }

    // Re-enable after a short delay
    setTimeout(() => {
      analyzeBtn.disabled = false;
      analyzeBtn.textContent = 'Analyze Now';
    }, 2000);
  });

  // Stop button handler
  stopBtn.addEventListener('click', async () => {
    stopBtn.disabled = true;
    stopBtn.textContent = 'Stopping...';

    try {
      await window.electron.stopInterview();
    } catch (err) {
      console.error('Failed to stop interview:', err);
      stopBtn.disabled = false;
      stopBtn.textContent = 'Stop Interview';
    }
  });

  // Custom window dragging with throttling
  let isDragging = false;
  let startX = 0;
  let startY = 0;
  let lastMoveTime = 0;
  const THROTTLE_MS = 16; // ~60fps

  dragHandle.addEventListener('mousedown', (e) => {
    e.preventDefault();
    isDragging = true;
    startX = e.screenX;
    startY = e.screenY;
    dragHandle.classList.add('dragging');
    window.electron.startWindowDrag();
  });

  document.addEventListener('mousemove', (e) => {
    if (!isDragging) return;

    const now = Date.now();
    if (now - lastMoveTime < THROTTLE_MS) return;
    lastMoveTime = now;

    const deltaX = e.screenX - startX;
    const deltaY = e.screenY - startY;
    window.electron.moveWindow(deltaX, deltaY);
  });

  document.addEventListener('mouseup', () => {
    if (isDragging) {
      isDragging = false;
      dragHandle.classList.remove('dragging');
    }
  });
});
