const state = require('../state');

// Exchange API key for JWT token
const exchangeApiKeyForJwt = async (serverUrl, apiKey) => {
  const response = await fetch(`${serverUrl}/auth/token`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${apiKey}`,
    },
  });

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Invalid API key');
    }
    const errorText = await response.text();
    throw new Error(`Token exchange failed: ${response.status} - ${errorText}`);
  }

  const data = await response.json();
  state.jwtToken = data.access_token;

  // Decode JWT to get permissions (JWT payload is base64url encoded)
  try {
    const payloadBase64 = state.jwtToken.split('.')[1];
    const payloadJson = Buffer.from(payloadBase64, 'base64url').toString('utf-8');
    const payload = JSON.parse(payloadJson);
    state.jwtPermissions = payload.permissions || [];
  } catch (e) {
    console.error('Failed to decode JWT:', e);
    state.jwtPermissions = [];
  }

  return data;
};

module.exports = {
  exchangeApiKeyForJwt
};
