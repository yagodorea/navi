// Add User page - create new users

document.addEventListener('DOMContentLoaded', async () => {
  const backBtn = document.getElementById('back-btn');
  const nameInput = document.getElementById('name');
  const emailInput = document.getElementById('email');
  const orgSearchInput = document.getElementById('org-search');
  const orgIdInput = document.getElementById('org-id');
  const orgDropdown = document.getElementById('org-dropdown');
  const teamIdInput = document.getElementById('team-id');
  const createBtn = document.getElementById('create-btn');
  const status = document.getElementById('status');

  // Organizations data
  let organizations = [];
  let filteredOrgs = [];
  let highlightedIndex = -1;

  // Fetch organizations on load
  const loadOrganizations = async () => {
    try {
      const result = await window.electron.getOrganizations();
      if (result.success) {
        organizations = result.organizations || [];
        filteredOrgs = [...organizations];
      } else {
        console.error('Failed to load organizations:', result.error);
      }
    } catch (err) {
      console.error('Error loading organizations:', err);
    }
  };

  await loadOrganizations();

  // Validate form and enable/disable create button
  const validateForm = () => {
    const name = nameInput.value.trim();
    const email = emailInput.value.trim();
    const orgId = orgIdInput.value.trim();

    // name, email, and org_id are required
    createBtn.disabled = !name || !email || !orgId;
  };

  // Render dropdown items
  const renderDropdown = () => {
    orgDropdown.innerHTML = '';

    if (filteredOrgs.length === 0) {
      const noResults = document.createElement('div');
      noResults.className = 'dropdown-item no-results';
      noResults.textContent = 'No organizations found';
      orgDropdown.appendChild(noResults);
    } else {
      filteredOrgs.forEach((org, index) => {
        const item = document.createElement('div');
        item.className = 'dropdown-item';
        if (index === highlightedIndex) {
          item.classList.add('highlighted');
        }
        item.textContent = org.name;
        item.dataset.id = org.id;
        item.addEventListener('click', () => selectOrg(org));
        orgDropdown.appendChild(item);
      });
    }
  };

  // Filter organizations based on search input
  const filterOrganizations = (query) => {
    const lowerQuery = query.toLowerCase();
    filteredOrgs = organizations.filter(org =>
      org.name.toLowerCase().includes(lowerQuery)
    );
    highlightedIndex = filteredOrgs.length > 0 ? 0 : -1;
    renderDropdown();
  };

  // Select an organization
  const selectOrg = (org) => {
    orgSearchInput.value = org.name;
    orgIdInput.value = org.id;
    orgSearchInput.classList.add('has-value');
    hideDropdown();
    validateForm();
  };

  // Show dropdown
  const showDropdown = () => {
    filterOrganizations(orgSearchInput.value);
    orgDropdown.classList.add('visible');
  };

  // Hide dropdown
  const hideDropdown = () => {
    orgDropdown.classList.remove('visible');
    highlightedIndex = -1;
  };

  // Handle search input
  orgSearchInput.addEventListener('input', () => {
    // Clear selected org if user types
    orgIdInput.value = '';
    orgSearchInput.classList.remove('has-value');
    filterOrganizations(orgSearchInput.value);
    validateForm();
  });

  // Show dropdown on focus
  orgSearchInput.addEventListener('focus', showDropdown);

  // Handle keyboard navigation
  orgSearchInput.addEventListener('keydown', (e) => {
    if (!orgDropdown.classList.contains('visible')) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        showDropdown();
        return;
      }
    }

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        if (highlightedIndex < filteredOrgs.length - 1) {
          highlightedIndex++;
          renderDropdown();
        }
        break;
      case 'ArrowUp':
        e.preventDefault();
        if (highlightedIndex > 0) {
          highlightedIndex--;
          renderDropdown();
        }
        break;
      case 'Enter':
        e.preventDefault();
        if (highlightedIndex >= 0 && highlightedIndex < filteredOrgs.length) {
          selectOrg(filteredOrgs[highlightedIndex]);
        }
        break;
      case 'Escape':
        hideDropdown();
        break;
    }
  });

  // Hide dropdown when clicking outside
  document.addEventListener('click', (e) => {
    if (!e.target.closest('.searchable-select')) {
      hideDropdown();
    }
  });

  // Input validation
  nameInput.addEventListener('input', validateForm);
  emailInput.addEventListener('input', validateForm);

  // Back button
  backBtn.addEventListener('click', () => {
    window.electron.closeAddUser();
  });

  // Create user
  createBtn.addEventListener('click', async () => {
    const name = nameInput.value.trim();
    const email = emailInput.value.trim();
    const orgId = orgIdInput.value.trim();
    const teamId = teamIdInput.value.trim() || null;

    // Basic email validation
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      status.textContent = 'Please enter a valid email address';
      status.style.color = '#f87171';
      return;
    }

    createBtn.disabled = true;
    status.textContent = 'Creating user...';
    status.style.color = '#a0a0a0';

    try {
      const result = await window.electron.createUser({
        name,
        email,
        org_id: orgId,
        team_id: teamId
      });

      if (result.success) {
        status.textContent = 'User created successfully!';
        status.style.color = '#4ade80';

        // Show the API key if returned
        if (result.apiKey) {
          status.innerHTML = `User created successfully!<br><br>
            <strong>API Key:</strong><br>
            <code style="background: #0f0f1a; padding: 8px; border-radius: 4px; display: block; margin-top: 8px; word-break: break-all; font-size: 11px;">${result.apiKey}</code>
            <br><small style="color: #fbbf24;">Save this key - it won't be shown again!</small>`;
        }

        // Clear form
        nameInput.value = '';
        emailInput.value = '';
        orgSearchInput.value = '';
        orgIdInput.value = '';
        orgSearchInput.classList.remove('has-value');
        teamIdInput.value = '';
        validateForm();
      } else {
        status.textContent = `Error: ${result.error}`;
        status.style.color = '#f87171';
        createBtn.disabled = false;
      }
    } catch (err) {
      status.textContent = `Error: ${err.message}`;
      status.style.color = '#f87171';
      createBtn.disabled = false;
    }
  });
});
