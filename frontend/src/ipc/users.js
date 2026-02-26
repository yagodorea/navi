const { ipcMain } = require('electron');
const { loadConfig } = require('../services/config');
const { createAddUserWindow, createUsersWindow } = require('../windows');
const state = require('../state');

const registerUsersHandlers = () => {
  // Open add user window
  ipcMain.handle('open-add-user', () => {
    const permissions = state.sessionData?.permissions || state.jwtPermissions || [];
    if (!permissions.includes('manage_users')) {
      return { error: 'You do not have permission to create users' };
    }

    createAddUserWindow();
    return { success: true };
  });

  // Close add user window
  ipcMain.handle('close-add-user', () => {
    if (state.windows.addUser && !state.windows.addUser.isDestroyed()) {
      state.windows.addUser.close();
    }
    return { success: true };
  });

  // Open users management window
  ipcMain.handle('open-users-window', () => {
    const permissions = state.sessionData?.permissions || state.jwtPermissions || [];
    if (!permissions.includes('manage_users')) {
      return { error: 'You do not have permission to manage users' };
    }

    createUsersWindow();
    return { success: true };
  });

  // Close users window
  ipcMain.handle('close-users-window', () => {
    if (state.windows.users && !state.windows.users.isDestroyed()) {
      state.windows.users.close();
    }
    return { success: true };
  });

  // Get all users
  ipcMain.handle('get-users', async () => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated' };
      }

      const response = await fetch(`${serverUrl}/users?include_api_keys=true`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to view users.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      const data = await response.json();
      return { success: true, users: data };
    } catch (err) {
      console.error('Get users error:', err);
      return { error: err.message };
    }
  });

  // Create user (without auto API key - for users management page)
  ipcMain.handle('create-user-only', async (_event, { name, email, org_id, team_id }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = { name, email, org_id };
      if (team_id) {
        body.team_id = team_id;
      }

      const response = await fetch(`${serverUrl}/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to create users.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return { success: true, user: data };
    } catch (err) {
      console.error('Create user error:', err);
      return { error: err.message };
    }
  });

  // Update user
  ipcMain.handle('update-user', async (_event, userId, { name, email, org_id, team_id }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = {};
      if (name !== undefined) body.name = name;
      if (email !== undefined) body.email = email;
      if (org_id !== undefined) body.org_id = org_id;
      if (team_id !== undefined) body.team_id = team_id;

      const response = await fetch(`${serverUrl}/users/${userId}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to update users.' };
        }
        if (response.status === 404) {
          return { error: 'User not found.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return { success: true, user: data };
    } catch (err) {
      console.error('Update user error:', err);
      return { error: err.message };
    }
  });

  // Delete user
  ipcMain.handle('delete-user', async (_event, userId) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const response = await fetch(`${serverUrl}/users/${userId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to delete users.' };
        }
        if (response.status === 404) {
          return { error: 'User not found.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      return { success: true };
    } catch (err) {
      console.error('Delete user error:', err);
      return { error: err.message };
    }
  });

  // Get API keys for a user
  ipcMain.handle('get-api-keys', async (_event, userId) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated' };
      }

      const url = userId
        ? `${serverUrl}/api-keys?user_id=${encodeURIComponent(userId)}`
        : `${serverUrl}/api-keys`;

      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to view API keys.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      const data = await response.json();
      return { success: true, apiKeys: data };
    } catch (err) {
      console.error('Get API keys error:', err);
      return { error: err.message };
    }
  });

  // Create API key
  ipcMain.handle('create-api-key', async (_event, { user_id, org_id, name, permissions, rate_limit }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = {
        user_id,
        org_id,
        permissions: permissions || [],
        rate_limit: rate_limit || 100
      };
      if (name) {
        body.name = name;
      }

      const response = await fetch(`${serverUrl}/api-keys`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to create API keys.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return { success: true, apiKey: data.value, keyId: data.id };
    } catch (err) {
      console.error('Create API key error:', err);
      return { error: err.message };
    }
  });

  // Delete (revoke) API key
  ipcMain.handle('delete-api-key', async (_event, keyId) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const response = await fetch(`${serverUrl}/api-keys/${keyId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to revoke API keys.' };
        }
        if (response.status === 404) {
          return { error: 'API key not found.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      return { success: true };
    } catch (err) {
      console.error('Delete API key error:', err);
      return { error: err.message };
    }
  });

  // Create a new user (with auto API key generation - for add user window)
  ipcMain.handle('create-user', async (_event, { name, email, org_id, team_id }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = { name, email, org_id };
      if (team_id) {
        body.team_id = team_id;
      }

      const response = await fetch(`${serverUrl}/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to create users.' };
        }
        const errorText = await response.text();
        console.log({ errorText });
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return {
        success: true,
        apiKey: data.api_key,
        userId: data.user_id
      };
    } catch (err) {
      console.error('Create user error:', err);
      return { error: err.message };
    }
  });
};

module.exports = { registerUsersHandlers };
