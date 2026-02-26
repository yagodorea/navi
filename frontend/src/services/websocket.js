const WebSocket = require('ws');
const state = require('../state');

// WebSocket connection
const connectWebSocket = (webSocketUrl, token) => {
  const urlWithToken = `${webSocketUrl}?token=${encodeURIComponent(token)}`;
  console.log('Connecting to WebSocket:', webSocketUrl);
  state.ws = new WebSocket(urlWithToken);

  state.ws.on('open', () => {
    console.log('WebSocket connected to', webSocketUrl);
    if (state.windows.overlay && !state.windows.overlay.isDestroyed()) {
      state.windows.overlay.webContents.send('websocket-ready');
    }
  });

  state.ws.on('message', (message) => {
    const text = message.toString();
    console.log('Received data:', text);
    try {
      const data = JSON.parse(text);
      if (state.windows.overlay && !state.windows.overlay.isDestroyed()) {
        if (data.type === 'transcription') {
          state.windows.overlay.webContents.send('overlay-text', data.text);
        } else if (data.type === 'analysis') {
          state.windows.overlay.webContents.send('overlay-analysis', data);
        } else if (data.type === 'system_message') {
          state.windows.overlay.webContents.send('system-message', data.message);
        } else if (data.type === 'analyze_now_ack' && data.triggered === false) {
          state.windows.overlay.webContents.send('system-message', data.message);
        }
      }
    } catch (err) {
      console.log(`Error parsing message: ${err.message}`);
    }
  });

  state.ws.on('close', () => {
    console.log('WebSocket disconnected');
  });

  state.ws.on('error', (err) => {
    console.error('WebSocket error:', err);
  });
};

module.exports = {
  connectWebSocket
};
