const { ipcMain, dialog } = require('electron');
const path = require('path');
const fs = require('fs');
const { loadConfig, saveConfig } = require('../services/config');
const { exchangeApiKeyForJwt } = require('../services/auth');
const { createAnalysisWindow } = require('../windows');
const state = require('../state');

const registerConfigHandlers = () => {
  ipcMain.handle('get-config', () => {
    return loadConfig();
  });

  // Validate API key
  ipcMain.handle('validate-api-key', async (_event, { serverUrl, apiKey }) => {
    try {
      await exchangeApiKeyForJwt(serverUrl, apiKey);

      // Save the config with validated credentials
      const config = loadConfig();
      config.serverUrl = serverUrl;
      config.apiKey = apiKey;
      saveConfig(config);

      return {
        success: true,
        message: 'API key is valid',
        permissions: state.jwtPermissions
      };
    } catch (error) {
      return {
        success: false,
        message: error.message
      };
    }
  });

  // Resize setup window for modal
  ipcMain.on('resize-setup-window', (_event, { height }) => {
    if (state.windows.setup && !state.windows.setup.isDestroyed()) {
      const [width] = state.windows.setup.getSize();
      state.windows.setup.setSize(width, height, true);
    }
  });

  // File selection dialog
  ipcMain.handle('select-file', async () => {
    const result = await dialog.showOpenDialog(state.windows.setup, {
      properties: ['openFile'],
      filters: [
        { name: 'Text Files', extensions: ['txt', 'md'] }
      ]
    });

    if (result.canceled || result.filePaths.length === 0) {
      return null;
    }

    const filePath = result.filePaths[0];
    return {
      path: filePath,
      name: path.basename(filePath)
    };
  });

  // Upload context file to server
  ipcMain.handle('upload-context', async (_event, {
    filePath,
    serverUrl,
    apiKey,
    systemPromptFile,
    analysisModel,
    analysisMode,
    analysisCadence,
    utterancesBetween,
    contextUtterances
  }) => {
    try {
      // Save all settings to config
      const config = loadConfig();
      config.serverUrl = serverUrl;
      config.apiKey = apiKey;
      config.systemPromptFile = systemPromptFile ? { path: systemPromptFile, name: path.basename(systemPromptFile) } : null;
      config.analysisModel = analysisModel;
      config.analysisMode = analysisMode;
      config.analysisCadence = analysisCadence;
      config.utterancesBetween = utterancesBetween;
      config.contextUtterances = contextUtterances;
      saveConfig(config);

      // Exchange API key for JWT token
      try {
        await exchangeApiKeyForJwt(serverUrl, apiKey);
        console.log('JWT token obtained successfully');
      } catch (jwtError) {
        return { error: jwtError.message };
      }

      // Read context file
      const fileBuffer = fs.readFileSync(filePath);
      const fileName = path.basename(filePath);

      // Create form data manually for Node.js
      const boundary = '----FormBoundary' + Math.random().toString(36).substring(2);
      const fileExt = path.extname(filePath).toLowerCase();

      let mimeType = 'application/octet-stream';
      if (fileExt === '.txt' || fileExt === '.md') mimeType = 'text/plain';

      // Build multipart body parts
      const parts = [];

      // Context file
      parts.push(Buffer.from(
        `--${boundary}\r\n` +
        `Content-Disposition: form-data; name="context_file"; filename="${fileName}"\r\n` +
        `Content-Type: ${mimeType}\r\n\r\n`
      ));
      parts.push(fileBuffer);

      // Audio sample rate
      parts.push(Buffer.from(
        `\r\n--${boundary}\r\n` +
        `Content-Disposition: form-data; name="audio_sample_rate"\r\n\r\n` +
        `16000`
      ));

      // System prompt file (optional)
      if (systemPromptFile && fs.existsSync(systemPromptFile)) {
        const systemPromptBuffer = fs.readFileSync(systemPromptFile);
        const systemPromptFileName = path.basename(systemPromptFile);
        parts.push(Buffer.from(
          `\r\n--${boundary}\r\n` +
          `Content-Disposition: form-data; name="system_prompt_file"; filename="${systemPromptFileName}"\r\n` +
          `Content-Type: text/plain\r\n\r\n`
        ));
        parts.push(systemPromptBuffer);
      }

      // Analysis model
      parts.push(Buffer.from(
        `\r\n--${boundary}\r\n` +
        `Content-Disposition: form-data; name="analysis_model"\r\n\r\n` +
        `${analysisModel}`
      ));

      // Analysis mode
      parts.push(Buffer.from(
        `\r\n--${boundary}\r\n` +
        `Content-Disposition: form-data; name="analysis_mode"\r\n\r\n` +
        `${analysisMode}`
      ));

      // Analysis cadence
      parts.push(Buffer.from(
        `\r\n--${boundary}\r\n` +
        `Content-Disposition: form-data; name="analysis_cadence"\r\n\r\n` +
        `${analysisCadence}`
      ));

      // Utterances between analysis
      parts.push(Buffer.from(
        `\r\n--${boundary}\r\n` +
        `Content-Disposition: form-data; name="utterances_between_analysis"\r\n\r\n` +
        `${utterancesBetween}`
      ));

      // Context utterances to send
      parts.push(Buffer.from(
        `\r\n--${boundary}\r\n` +
        `Content-Disposition: form-data; name="context_utterances_to_send"\r\n\r\n` +
        `${contextUtterances}`
      ));

      // End boundary
      parts.push(Buffer.from(`\r\n--${boundary}--\r\n`));

      const body = Buffer.concat(parts);

      // Make POST request using JWT token
      const response = await fetch(`${serverUrl}/sessions`, {
        method: 'POST',
        headers: {
          'Content-Type': `multipart/form-data; boundary=${boundary}`,
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: body
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please check your API key.' };
        }
        if (response.status === 403) {
          return { error: 'Access denied. Your API key does not have permission for this action.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();

      // Store session data (using JWT token for auth)
      state.sessionData = {
        websocketUrl: data.websocket_url,
        initialAnalysis: data.initial_analysis,
        jwtToken: state.jwtToken,
        permissions: state.jwtPermissions
      };

      // Close setup window and open analysis window
      if (state.windows.setup) {
        state.windows.setup.close();
      }
      createAnalysisWindow();

      return { success: true };
    } catch (err) {
      console.error('Upload error:', err);
      return { error: err.message };
    }
  });

  // Get analysis data for analysis window
  ipcMain.handle('get-analysis-data', () => {
    return state.sessionData?.initialAnalysis || null;
  });

  // Get current permissions from JWT
  ipcMain.handle('get-permissions', () => {
    return state.sessionData?.permissions || state.jwtPermissions || [];
  });
};

module.exports = { registerConfigHandlers };
