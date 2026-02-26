// Organizations management page

document.addEventListener('DOMContentLoaded', async () => {
  const backBtn = document.getElementById('back-btn');
  const addOrgBtn = document.getElementById('add-org-btn');
  const searchInput = document.getElementById('search-input');
  const orgsList = document.getElementById('orgs-list');
  const statusEl = document.getElementById('status');

  // Organization modal elements
  const orgModal = document.getElementById('org-modal');
  const orgModalTitle = document.getElementById('org-modal-title');
  const orgIdInput = document.getElementById('org-id');
  const orgNameInput = document.getElementById('org-name');
  const orgSizeInput = document.getElementById('org-size');
  const orgWebsiteInput = document.getElementById('org-website');
  const saveOrgBtn = document.getElementById('save-org-btn');

  // Team modal elements
  const teamModal = document.getElementById('team-modal');
  const teamOrgIdInput = document.getElementById('team-org-id');
  const teamNameInput = document.getElementById('team-name');
  const addTeamBtn = document.getElementById('add-team-btn');

  // Position modal elements
  const positionModal = document.getElementById('position-modal');

  // Confirm modal elements
  const confirmModal = document.getElementById('confirm-modal');
  const confirmTitle = document.getElementById('confirm-title');
  const confirmMessage = document.getElementById('confirm-message');
  const confirmDeleteBtn = document.getElementById('confirm-delete-btn');

  // Data
  let organizations = [];
  let pendingDeleteAction = null;

  // Show status message
  const showStatus = (message, type = 'success') => {
    statusEl.textContent = message;
    statusEl.className = `status-message visible ${type}`;
    setTimeout(() => {
      statusEl.classList.remove('visible');
    }, 3000);
  };

  // Load organizations from API
  const loadOrganizations = async () => {
    try {
      const result = await window.electron.getOrganizations();
      if (result.success) {
        organizations = result.organizations || [];
        // Load positions for each organization
        for (const org of organizations) {
          try {
            const posResult = await window.electron.getPositions(org.id);
            if (posResult.success) {
              org.positions = posResult.positions || [];
            } else {
              org.positions = [];
            }
          } catch (err) {
            console.error(`Failed to load positions for org ${org.id}:`, err);
            org.positions = [];
          }
        }
        renderOrganizations();
      } else {
        showStatus(result.error || 'Failed to load organizations', 'error');
      }
    } catch (err) {
      showStatus(`Error: ${err.message}`, 'error');
    }
  };

  // Escape HTML to prevent XSS
  const escapeHtml = (text) => {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  };

  // Format website URL
  const formatWebsite = (website) => {
    if (!website) return '';
    // Remove protocol for display
    return website.replace(/^https?:\/\//, '');
  };

  // Render organizations list
  const renderOrganizations = () => {
    const searchTerm = searchInput.value.toLowerCase();
    const filteredOrgs = organizations.filter(org =>
      org.name.toLowerCase().includes(searchTerm)
    );

    if (filteredOrgs.length === 0) {
      orgsList.innerHTML = `<div class="empty-state">${organizations.length === 0 ? 'No organizations found. Click "Add Organization" to create one.' : 'No organizations match your search.'}</div>`;
      return;
    }

    orgsList.innerHTML = filteredOrgs.map(org => {
      const teamsCount = org.teams ? org.teams.length : 0;
      return `
      <div class="org-card" data-org-id="${org.id}">
        <div class="org-header" data-action="toggle" data-org-id="${org.id}">
          <div class="org-icon">🏢</div>
          <div class="org-info">
            <div class="org-name">${escapeHtml(org.name)}</div>
            <div class="org-meta">
              ${org.website ? `<span class="org-website">${escapeHtml(formatWebsite(org.website))}</span>` : ''}
              ${org.size ? `<span class="org-size">${org.size} employees</span>` : ''}
              <span class="org-teams-count" id="teams-count-${org.id}">${teamsCount} team${teamsCount !== 1 ? 's' : ''}</span>
            </div>
          </div>
          <span class="expand-icon">&#9662;</span>
          <div class="org-actions">
            <button class="edit-btn" data-action="edit" data-org-id="${org.id}">Edit</button>
            <button class="delete-btn" data-action="delete" data-org-id="${org.id}" data-org-name="${escapeHtml(org.name)}">Delete</button>
          </div>
        </div>
        <div class="org-details" id="details-${org.id}">
          <div class="teams-section">
            <div class="teams-header">
              <h3>Teams</h3>
              <button class="add-team-btn" data-action="add-team" data-org-id="${org.id}">+ Add Team</button>
            </div>
            <div class="teams-list" id="teams-list-${org.id}">
              ${renderTeams(org.id, org.teams || [])}
            </div>
          </div>
          <div class="positions-section">
            <div class="positions-header">
              <h3>Positions (Roles)</h3>
              <button class="add-position-btn" data-action="add-position" data-org-id="${org.id}">+ Add Position</button>
            </div>
            <div class="positions-list" id="positions-list-${org.id}">
              ${renderPositions(org.id, org.positions || [], org.teams || [])}
            </div>
          </div>
        </div>
      </div>
      `;
    }).join('');
  };

  // Render teams for an organization
  const renderTeams = (orgId, teams) => {
    if (teams.length === 0) {
      return '<div class="no-teams">No teams. Click "+ Add Team" to create one.</div>';
    }

    return teams.map(team => `
      <div class="team-item">
        <span class="team-name">${escapeHtml(team.name)}</span>
        <button class="remove-team-btn" data-action="remove-team" data-org-id="${orgId}" data-team-name="${escapeHtml(team.name)}">Remove</button>
      </div>
    `).join('');
  };

  // Render positions for an organization
  const renderPositions = (orgId, positions, teams) => {
    if (positions.length === 0) {
      return '<div class="no-positions">No positions. Click "+ Add Position" to create one.</div>';
    }

    return positions.map(position => {
      const team = teams?.find(t => t.id === position.team_id);
      return `
      <div class="position-item">
        <div class="position-info">
          <div class="position-name">
            ${escapeHtml(position.name)}
            ${team ? `<span class="position-team-badge">${escapeHtml(team.name)}</span>` : `<span class="position-org-badge">Organization</span>`}
          </div>
          ${position.description ? `<div class="position-description">${escapeHtml(position.description)}</div>` : ''}
        </div>
        <button class="delete-position-btn" data-action="delete-position" data-org-id="${orgId}" data-position-id="${position.id}">Delete</button>
      </div>
      `;
    }).join('');
  };

  // Toggle organization details
  const toggleOrgDetails = (orgId) => {
    const card = document.querySelector(`.org-card[data-org-id="${orgId}"]`);
    const wasExpanded = card.classList.contains('expanded');

    // Close all other expanded cards
    document.querySelectorAll('.org-card.expanded').forEach(c => {
      c.classList.remove('expanded');
    });

    if (!wasExpanded) {
      card.classList.add('expanded');
    }
  };

  // Edit organization
  const editOrg = (orgId) => {
    const org = organizations.find(o => o.id === orgId);
    if (!org) return;

    orgModalTitle.textContent = 'Edit Organization';
    orgIdInput.value = org.id;
    orgNameInput.value = org.name;
    orgSizeInput.value = org.size || '';
    orgWebsiteInput.value = org.website || '';

    orgModal.classList.add('visible');
  };

  // Confirm delete organization
  const confirmDeleteOrg = (orgId, orgName) => {
    confirmTitle.textContent = 'Delete Organization';
    confirmMessage.textContent = `Are you sure you want to delete "${orgName}"? This action cannot be undone.`;
    pendingDeleteAction = async () => {
      try {
        const result = await window.electron.deleteOrganization(orgId);
        if (result.success) {
          organizations = organizations.filter(o => o.id !== orgId);
          renderOrganizations();
          showStatus('Organization deleted successfully');
        } else {
          showStatus(result.error || 'Failed to delete organization', 'error');
        }
      } catch (err) {
        showStatus(`Error: ${err.message}`, 'error');
      }
    };
    confirmModal.classList.add('visible');
  };

  // Open add team modal
  const openAddTeamModal = (orgId) => {
    teamOrgIdInput.value = orgId;
    teamNameInput.value = '';
    teamModal.classList.add('visible');
  };

  // Confirm remove team
  const confirmRemoveTeam = (orgId, teamName) => {
    confirmTitle.textContent = 'Remove Team';
    confirmMessage.textContent = `Are you sure you want to remove the team "${teamName}"?`;
    pendingDeleteAction = async () => {
      try {
        const result = await window.electron.removeOrganizationTeam(orgId, teamName);
        if (result.success) {
          // Update local data
          const org = organizations.find(o => o.id === orgId);
          if (org) {
            org.teams = result.organization.teams || [];
            // Re-render just this organization's teams
            const teamsList = document.getElementById(`teams-list-${orgId}`);
            const teamsCount = document.getElementById(`teams-count-${orgId}`);
            if (teamsList) {
              teamsList.innerHTML = renderTeams(orgId, org.teams);
            }
            if (teamsCount) {
              teamsCount.textContent = `${org.teams.length} team${org.teams.length !== 1 ? 's' : ''}`;
            }
          }
          showStatus('Team removed successfully');
        } else {
          showStatus(result.error || 'Failed to remove team', 'error');
        }
      } catch (err) {
        showStatus(`Error: ${err.message}`, 'error');
      }
    };
    confirmModal.classList.add('visible');
  };

  // Open add position modal
  const openAddPositionModal = (orgId) => {
    const org = organizations.find(o => o.id === orgId);
    if (!org) return;

    document.getElementById('position-org-id').value = orgId;
    document.getElementById('position-name').value = '';
    document.getElementById('position-description').value = '';

    // Populate team dropdown
    const teamSelect = document.getElementById('position-team');
    teamSelect.innerHTML = '<option value="">Organization Level (no team)</option>' +
      (org.teams || []).map(t => `<option value="${t.id}">${escapeHtml(t.name)}</option>`).join('');

    document.getElementById('position-modal').classList.add('visible');
  };

  // Confirm delete position
  const confirmDeletePosition = (orgId, positionId) => {
    const org = organizations.find(o => o.id === orgId);
    const position = org?.positions?.find(p => p.id === positionId);
    if (!position) return;

    confirmTitle.textContent = 'Delete Position';
    confirmMessage.textContent = `Are you sure you want to delete "${position.name}"?`;
    pendingDeleteAction = async () => {
      try {
        const result = await window.electron.deletePosition(positionId);
        if (result.success) {
          org.positions = org.positions.filter(p => p.id !== positionId);
          const positionsList = document.getElementById(`positions-list-${orgId}`);
          if (positionsList) {
            positionsList.innerHTML = renderPositions(orgId, org.positions, org.teams);
          }
          showStatus('Position deleted successfully');
        } else {
          showStatus(result.error || 'Failed to delete position', 'error');
        }
      } catch (err) {
        showStatus(`Error: ${err.message}`, 'error');
      }
    };
    confirmModal.classList.add('visible');
  };

  // Modal close handlers
  document.querySelectorAll('[data-close-modal]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.modal.visible').forEach(modal => {
        modal.classList.remove('visible');
      });
    });
  });

  // Close modal when clicking outside
  document.querySelectorAll('.modal').forEach(modal => {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) {
        modal.classList.remove('visible');
      }
    });
  });

  // Save organization
  saveOrgBtn.addEventListener('click', async () => {
    const orgId = orgIdInput.value;
    const name = orgNameInput.value.trim();
    const size = orgSizeInput.value.trim() ? parseInt(orgSizeInput.value, 10) : undefined;
    const website = orgWebsiteInput.value.trim() || undefined;

    if (!name) {
      showStatus('Please enter an organization name', 'error');
      return;
    }

    saveOrgBtn.disabled = true;

    try {
      let result;
      if (orgId) {
        // Update existing organization
        result = await window.electron.updateOrganization(orgId, { name, size, website });
      } else {
        // Create new organization
        result = await window.electron.createOrganization({ name, size, website });
      }

      if (result.success) {
        orgModal.classList.remove('visible');
        await loadOrganizations();
        showStatus(orgId ? 'Organization updated successfully' : 'Organization created successfully');
      } else {
        showStatus(result.error || 'Failed to save organization', 'error');
      }
    } catch (err) {
      showStatus(`Error: ${err.message}`, 'error');
    } finally {
      saveOrgBtn.disabled = false;
    }
  });

  // Add team
  addTeamBtn.addEventListener('click', async () => {
    const orgId = teamOrgIdInput.value;
    const teamName = teamNameInput.value.trim();

    if (!teamName) {
      showStatus('Please enter a team name', 'error');
      return;
    }

    addTeamBtn.disabled = true;

    try {
      const result = await window.electron.addOrganizationTeam(orgId, teamName);

      if (result.success) {
        teamModal.classList.remove('visible');

        // Update local data
        const org = organizations.find(o => o.id === orgId);
        if (org) {
          org.teams = result.organization.teams || [];
          // Re-render just this organization's teams
          const teamsList = document.getElementById(`teams-list-${orgId}`);
          const teamsCount = document.getElementById(`teams-count-${orgId}`);
          if (teamsList) {
            teamsList.innerHTML = renderTeams(orgId, org.teams);
          }
          if (teamsCount) {
            teamsCount.textContent = `${org.teams.length} team${org.teams.length !== 1 ? 's' : ''}`;
          }
        }
        showStatus('Team added successfully');
      } else {
        showStatus(result.error || 'Failed to add team', 'error');
      }
    } catch (err) {
      showStatus(`Error: ${err.message}`, 'error');
    } finally {
      addTeamBtn.disabled = false;
    }
  });

  // Save position
  document.getElementById('save-position-btn').addEventListener('click', async () => {
    const orgId = document.getElementById('position-org-id').value;
    const name = document.getElementById('position-name').value.trim();
    const description = document.getElementById('position-description').value.trim() || undefined;
    const teamId = document.getElementById('position-team').value || undefined;

    if (!name) {
      showStatus('Please enter a position name', 'error');
      return;
    }

    const saveBtn = document.getElementById('save-position-btn');
    saveBtn.disabled = true;

    try {
      const result = await window.electron.createPosition(orgId, { name, description, teamId });

      if (result.success) {
        positionModal.classList.remove('visible');
        // Update local data
        const org = organizations.find(o => o.id === orgId);
        if (org) {
          org.positions = result.positions || [];
          const positionsList = document.getElementById(`positions-list-${orgId}`);
          if (positionsList) {
            positionsList.innerHTML = renderPositions(orgId, org.positions, org.teams);
          }
        }
        showStatus('Position added successfully');
      } else {
        showStatus(result.error || 'Failed to add position', 'error');
      }
    } catch (err) {
      showStatus(`Error: ${err.message}`, 'error');
    } finally {
      saveBtn.disabled = false;
    }
  });

  // Confirm delete action
  confirmDeleteBtn.addEventListener('click', async () => {
    confirmModal.classList.remove('visible');
    if (pendingDeleteAction) {
      await pendingDeleteAction();
      pendingDeleteAction = null;
    }
  });

  // Add organization button
  addOrgBtn.addEventListener('click', () => {
    orgModalTitle.textContent = 'Add Organization';
    orgIdInput.value = '';
    orgNameInput.value = '';
    orgSizeInput.value = '';
    orgWebsiteInput.value = '';
    orgModal.classList.add('visible');
  });

  // Back button
  backBtn.addEventListener('click', () => {
    window.electron.closeOrganizationsWindow();
  });

  // Event delegation for dynamically created buttons
  orgsList.addEventListener('click', async (e) => {
    const target = e.target.closest('[data-action]');
    if (!target) return;

    const action = target.dataset.action;
    const orgId = target.dataset.orgId;

    switch (action) {
      case 'toggle':
        toggleOrgDetails(orgId);
        break;
      case 'edit':
        e.stopPropagation();
        editOrg(orgId);
        break;
      case 'delete':
        e.stopPropagation();
        confirmDeleteOrg(orgId, target.dataset.orgName);
        break;
      case 'add-team':
        openAddTeamModal(orgId);
        break;
      case 'remove-team':
        confirmRemoveTeam(orgId, target.dataset.teamName);
        break;
      case 'add-position':
        openAddPositionModal(orgId);
        break;
      case 'delete-position':
        confirmDeletePosition(orgId, target.dataset.positionId);
        break;
    }
  });

  // Search
  searchInput.addEventListener('input', () => {
    renderOrganizations();
  });

  // Initial load
  await loadOrganizations();
});
