// Committee Dashboard JavaScript

// Console logging helper
const DEBUG = true;
function log(section, message, data = null) {
  if (DEBUG) {
    console.log(`[COMMITTEE-${section}] ${message}`, data || '');
  }
}

const committeeState = {
  complaints: [],
  notices: [],
  quickStats: {
    openTickets: 0,
    resolvedTickets: 0,
  },
  upcomingMeetingText: 'No meetings scheduled',
  loading: {
    dashboard: false,
    notices: false,
  },
  errors: {
    dashboard: null,
    notices: null,
  }
};

function setCommitteeState(changes) {
  for (const [key, value] of Object.entries(changes)) {
    if (key === 'quickStats' && typeof value === 'object') {
      committeeState.quickStats = {
        ...committeeState.quickStats,
        ...value
      };
      continue;
    }

    if (typeof value === 'object' && value !== null && !Array.isArray(value) && typeof committeeState[key] === 'object') {
      committeeState[key] = {
        ...committeeState[key],
        ...value
      };
      continue;
    }

    committeeState[key] = value;
  }

  renderCommitteeProfile();
}

function renderCommitteeStats() {
  const openTicketsEl = document.getElementById('profile-tickets-open');
  const resolvedTicketsEl = document.getElementById('profile-tickets-resolved');
  const openValue = Number.isFinite(committeeState.quickStats.openTickets) ? committeeState.quickStats.openTickets : '--';
  const resolvedValue = Number.isFinite(committeeState.quickStats.resolvedTickets) ? committeeState.quickStats.resolvedTickets : '--';

  if (openTicketsEl) openTicketsEl.textContent = openValue;
  if (resolvedTicketsEl) resolvedTicketsEl.textContent = resolvedValue;
}

function deriveUpcomingMeetingText(notices) {
  if (!Array.isArray(notices) || notices.length === 0) {
    return 'No meetings scheduled';
  }

  const normalized = notices.map(n => ({
    ...n,
    matchText: `${n.title || ''} ${n.body || ''}`.toLowerCase()
  }));

  const meetingNotice = normalized.find(n => /\b(meeting|agm|general meeting|committee meeting|notice of meeting|board meeting)\b/.test(n.matchText));
  if (meetingNotice) {
    const when = meetingNotice.expires_at ? ` on ${formatDate(meetingNotice.expires_at)}` : '';
    return `Next meeting: ${meetingNotice.title}${when}`;
  }

  const futureNotice = normalized
    .filter(n => n.expires_at && new Date(n.expires_at) > new Date())
    .sort((a, b) => new Date(a.expires_at) - new Date(b.expires_at))[0];

  if (futureNotice) {
    return `Upcoming notice: ${futureNotice.title} expires on ${formatDate(futureNotice.expires_at)}`;
  }

  const pinnedNotice = normalized.find(n => n.is_pinned);
  if (pinnedNotice) {
    return `Pinned notice: ${pinnedNotice.title}`;
  }

  return `Latest update: ${normalized[0].title}`;
}

function renderCommitteeUpcoming() {
  const upcomingEl = document.getElementById('profile-next-meeting');
  if (!upcomingEl) return;

  upcomingEl.textContent = committeeState.upcomingMeetingText;
  document.getElementById('dashboard-upcoming').textContent = committeeState.upcomingMeetingText;
  upcomingEl.className = `small ${committeeState.upcomingMeetingText.startsWith('No meetings') ? 'text-muted' : 'text-dark'}`;
}

function renderCommitteeProfile() {
  renderCommitteeStats();
  renderCommitteeUpcoming();
}

document.addEventListener('DOMContentLoaded', () => {
  console.log('[COMMITTEE] DOMContentLoaded fired');
  console.log('[COMMITTEE] requireAuth available:', typeof requireAuth);
  console.log('[COMMITTEE] auth.isAuthenticated:', typeof auth !== 'undefined' ? auth.isAuthenticated() : 'auth not defined');
  
  if (!requireAuth()) return;
  if (!['admin', 'secretary', 'treasurer', 'committee'].includes(localStorage.getItem('panchayat_role'))) {
    window.location.href = '/login/';
    return;
  }

  console.log('[COMMITTEE] Auth check passed');

  // Tab navigation
  document.querySelectorAll('.sidebar .nav-link').forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const tabId = link.dataset.tab;
      console.log('[COMMITTEE] Nav link clicked, tabId:', tabId);
      switchTab(tabId);
    });
  });

  // Set default month
  const now = new Date();
  const monthStr = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0');
  const monthInput = document.getElementById('maintenance-month');
  const duesMonthInput = document.getElementById('dues-month');
  if (monthInput) monthInput.value = monthStr;
  if (duesMonthInput) duesMonthInput.value = monthStr;

  loadDashboard();
  loadProfile();
  loadComplaints();
  loadNotices();
  loadMaintenance();
  loadDues();
  loadBookings();
  connectEmergencyWebSocket();
  invalidateAlertSnapshot = watchActiveAlerts(alerts => {
    const previous = new Set(activeEmergencies.map(a => a.id));
    if (previous.size === alerts.length && alerts.every(a => previous.has(a.id))) return;
    activeEmergencies = alerts;
    sortActiveEmergencies();
    renderActiveEmergencies();
    updateFireModalState();
    updateSirenState();
    updateEmergencyPanelVisibility();
  });

  document.getElementById('edit-profile-form')?.addEventListener('submit', saveProfile);
});

function switchTab(tabId) {
  console.log('[COMMITTEE] switchTab called with:', tabId);
  console.log('[COMMITTEE] Looking for element: tab-' + tabId);
  console.log('[COMMITTEE] Element found:', !!document.getElementById('tab-' + tabId));
  
  // Hide all tab contents
  const allTabs = document.querySelectorAll('.tab-content');
  console.log('[COMMITTEE] Found tab-content elements:', allTabs.length);
  allTabs.forEach(t => {
    t.classList.add('d-none');
    t.classList.remove('active');
  });
  
  // Remove active from all nav links
  const allNavLinks = document.querySelectorAll('.sidebar .nav-link');
  console.log('[COMMITTEE] Found nav-link elements:', allNavLinks.length);
  allNavLinks.forEach(l => l.classList.remove('active'));
  
  // Show target tab
  const target = document.getElementById('tab-' + tabId);
  if (target) {
    target.classList.remove('d-none');
    target.classList.add('active');
    console.log('[COMMITTEE] Target tab classes:', target.className);
  }
  
  // Activate nav link
  const activeLink = document.querySelector('.sidebar [data-tab="' + tabId + '"]');
  if (activeLink) {
    activeLink.classList.add('active');
    document.getElementById('current-section').textContent = activeLink.textContent.trim();
    console.log('[COMMITTEE] Active link found');
  }
}

// Dashboard - AI Summary
let _aiSummaryTimer = null;

async function loadAISummary(forceRefresh = false) {
  const content = document.getElementById('ai-summary-content');
  if (!content) return;

  if (!forceRefresh && content.querySelector('.spinner')) {
    content.innerHTML = '<div class="spinner"></div>';
  }
  
  try {
    const url = forceRefresh ? '/ai/summary/?refresh=true' : '/ai/summary/';
    const res = await api.get(url);
    const data = await res.json();

    if (data.success && data.data) {
      const d = data.data;
      const count = d.complaint_count || 0;
      const categories = d.today_categories || [];
      const generatedAt = d.generated_at ? new Date(d.generated_at).toLocaleTimeString() : '';

      let headlineHtml = '';
      if (count === 0) {
        headlineHtml = `
          <div style="display:inline-flex;align-items:center;gap:8px;background:#e8f5e9;color:#2e7d32;padding:10px 16px;border-radius:8px;font-weight:600;margin-bottom:12px;">
            <i class="fas fa-check-circle"></i>
            No complaints submitted today.
          </div>`;
      } else {
        const headline = d.headline || `${count} complaint${count !== 1 ? 's' : ''} submitted today related to ${categories.join(', ')}.`;
        const categoryBadges = categories.map(cat =>
          `<span class="summary-topic">${cat}</span>`
        ).join('');
        headlineHtml = `
          <div class="summary-headline">
            <div style="font-size:15px;font-weight:700;margin-bottom:6px;">
              <i class="fas fa-exclamation-circle me-2" style="color:var(--warning)"></i>${headline}
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:4px;">${categoryBadges}</div>
          </div>`;
      }

      let narrativeHtml = '';
      if (d.summary && d.summary.trim()) {
        narrativeHtml = `<div style="font-size:13px;color:var(--text-secondary,#666);line-height:1.6;">${d.summary.replace(/\n/g, '<br>')}</div>`;
      }

      content.innerHTML = headlineHtml + narrativeHtml +
        `<small class="text-muted d-block mt-2">Updated at ${generatedAt}${data.cached ? ' · cached' : ''}</small>`;
    } else {
      content.innerHTML = '<p class="text-danger">No summary available</p>';
    }
  } catch (e) {
    content.innerHTML = '<p class="text-danger">Failed to load summary. Check your connection.</p>';
  }

  // Auto-refresh every 60 seconds
  clearTimeout(_aiSummaryTimer);
  _aiSummaryTimer = setTimeout(() => loadAISummary(false), 60000);
}


async function loadDashboard() {
  loadAISummary();

  const [complaintsRes, duesRes, noticesRes] = await Promise.all([
    api.get('/complaints/'),
    api.get('/finance/dues/'),
    api.get('/notices/')
  ]);

  const complaints = (await complaintsRes.json()).results || [];
  const duesPage = await duesRes.json();
  const notices = (await noticesRes.json()).results || [];

  // Get today's date in local timezone
  const now = new Date();
  const todayStr = now.toISOString().split('T')[0];
  console.log('[DASHBOARD] Today date string:', todayStr);
  console.log('[DASHBOARD] Complaints sample:', complaints.slice(0, 3).map(c => ({ id: c.id, status: c.status, updated_at: c.updated_at })));

  // Count resolved today - check both updated_at and resolved_at
  const todayResolved = complaints.filter(c => {
    if (c.status !== 'resolved') return false;
    const updated = c.updated_at || c.resolved_at;
    if (!updated) return false;
    // Handle both formats: "2026-04-08T..." and "2026-04-08"
    return updated.startsWith(todayStr);
  }).length;

  console.log('[DASHBOARD] Today resolved count:', todayResolved);

  const openTickets = complaints.filter(c => c.status === 'open').length;
  const resolvedTickets = complaints.filter(c => c.status === 'resolved').length;

  setCommitteeState({
    complaints,
    quickStats: {
      openTickets,
      resolvedTickets
    },
    errors: {
      dashboard: null
    }
  });

  document.getElementById('stat-open').textContent = openTickets;
  document.getElementById('stat-resolved').textContent = todayResolved;
  document.getElementById('stat-pending-dues').textContent = duesPage.unpaid_count ?? 0;
  document.getElementById('stat-notices').textContent = notices.length;
}

// Complaints
async function loadComplaints(status = '', priority = '', category = '') {
  let url = '/complaints/';
  const params = [];
  if (status) params.push(`status=${status}`);
  if (priority) params.push(`priority=${priority}`);
  if (category) params.push(`category=${category}`);
  if (params.length) url += '?' + params.join('&');

  const tbody = document.getElementById('complaints-tbody');
  tbody.innerHTML = '<tr><td colspan="9" class="text-center py-4"><div class="spinner"></div></td></tr>';

  try {
    const res = await api.get(url);
    const data = await res.json();
    const complaints = data.results || [];
    
    if (complaints.length === 0) {
      tbody.innerHTML = '<tr><td colspan="9" class="text-center text-muted py-4">No complaints found</td></tr>';
      return;
    }

    tbody.innerHTML = complaints.map(c => `
      <tr class="complaint-row" data-id="${c.id}">
        <td data-label="Details"><button class="btn btn-sm btn-outline-primary toggle-details" aria-label="Toggle complaint details"><i class="fas fa-chevron-right"></i></button></td>
        <td data-label="ID">#${c.id}</td>
        <td data-label="Flat">${c.flat_no || c.wing ? (c.wing ? c.wing + '-' : '') + (c.flat_no || '-') : '-'}</td>
        <td data-label="Title">${c.title}</td>
        <td data-label="Category"><span class="badge badge-secondary">${c.category}</span></td>
        <td data-label="Priority"><span class="badge badge-${c.priority === 'urgent' ? 'danger' : c.priority === 'medium' ? 'warning' : 'info'}">${c.priority}</span></td>
        <td data-label="Status"><span class="badge badge-${c.status === 'open' ? 'danger' : c.status === 'resolved' ? 'success' : 'warning'}">${c.status.replace('_', ' ')}</span></td>
        <td data-label="Assigned">${c.assigned_to_name || '-'}</td>
        <td data-label="Date">${formatDate(c.created_at)}</td>
      </tr>
      <tr class="complaint-details-row d-none">
        <td colspan="9" class="bg-light p-3">
          <div class="complaint-details" id="complaint-details-${c.id}">
            <div class="text-center"><div class="spinner"></div></div>
          </div>
        </td>
      </tr>
    `).join('');

    document.querySelectorAll('.toggle-details').forEach(btn => {
      btn.addEventListener('click', async (e) => {
        const row = e.target.closest('tr');
        const detailsRow = row.nextElementSibling;
        const complaintId = row.dataset.id;
        
        detailsRow.classList.toggle('d-none');
        e.target.closest('button').classList.toggle('fa-rotate-90');
        
        if (!detailsRow.classList.contains('d-none')) {
          loadComplaintDetails(complaintId);
        }
      });
    });
  } catch (e) {
    console.error('Complaints load error:', e);
    tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger py-4">Failed to load complaints</td></tr>';
  }
}

document.getElementById('complaint-status')?.addEventListener('change', () => {
  loadComplaints(
    document.getElementById('complaint-status').value,
    document.getElementById('complaint-priority').value,
    document.getElementById('complaint-category').value
  );
});

document.getElementById('complaint-priority')?.addEventListener('change', () => {
  loadComplaints(
    document.getElementById('complaint-status').value,
    document.getElementById('complaint-priority').value,
    document.getElementById('complaint-category').value
  );
});

document.getElementById('complaint-category')?.addEventListener('change', () => {
  loadComplaints(
    document.getElementById('complaint-status').value,
    document.getElementById('complaint-priority').value,
    document.getElementById('complaint-category').value
  );
});

// Load complaint details for editing
async function loadComplaintDetails(complaintId) {
  const container = document.getElementById(`complaint-details-${complaintId}`);
  if (!container) return;

  try {
    const url = `/complaints/${complaintId}/`;
    console.log('[COMPLAINT] GET URL:', url);
    const res = await api.get(url);
    console.log('[COMPLAINT] GET response status:', res.status);
    const data = await res.json();
    console.log('[COMPLAINT] GET response data:', data);
    
    if (!data.id) {
      container.innerHTML = '<div class="text-danger">Failed to load details. ' + (data.message || '') + '</div>';
      return;
    }

    const c = data;
    const canEdit = c.can_edit !== false;
    console.log('[COMPLAINT] can_edit:', c.can_edit, 'canEdit:', canEdit);
    
    container.innerHTML = `
      <div class="row">
        <div class="col-md-8">
          <h6 class="fw-bold">Description</h6>
          <p class="text-muted">${c.description || 'No description'}</p>
          
          ${c.ai_transcript ? `
          <h6 class="fw-bold mt-3">Voice Transcript</h6>
          <p class="text-muted">${c.ai_transcript}</p>
          ` : ''}
          
          ${c.audio_file_path ? `
          <h6 class="fw-bold mt-3">Voice Complaint</h6>
          <audio controls class="w-100 mb-3">
            <source src="${c.audio_file_path}" type="audio/mpeg">
            Your browser does not support audio.
          </audio>
          ` : ''}

          ${c.proof_image ? `
          <h6 class="fw-bold mt-3">Proof of Complaint</h6>
          <div class="mb-3">
            <img src="${c.proof_image}" class="img-fluid rounded border cursor-pointer" style="max-height: 200px; object-fit: contain; display: block;" onclick="showComplaintPhotoModal('${c.proof_image}', '${(c.title || 'Complaint Photo').replace(/'/g, "\\'")}')" title="Click to view full size">
          </div>
          ` : ''}
          
          <h6 class="fw-bold mt-3">Notes</h6>
          <div id="complaint-notes-${c.id}" class="mb-2">
            ${c.notes && c.notes.length > 0 ? c.notes.map(n => `
              <div class="border rounded p-2 mb-2">
                <small class="text-muted">${n.author_name} - ${new Date(n.created_at).toLocaleString()}</small>
                <p class="mb-0">${n.note}</p>
              </div>
            `).join('') : '<small class="text-muted">No notes yet</small>'}
          </div>
          ${canEdit ? `
          <div class="input-group mb-3">
            <input type="text" class="form-control" id="note-input-${c.id}" placeholder="Add internal note..." aria-label="Internal note">
            <button class="btn btn-outline-primary" id="add-note-btn-${c.id}" data-id="${c.id}">Add Note</button>
          </div>
          ` : ''}
        </div>
        <div class="col-md-4">
          <h6 class="fw-bold">Actions</h6>
          ${canEdit ? `
          <div class="mb-3">
            <label class="form-label small" for="status-${c.id}">Status</label>
            <select class="form-select" id="status-${c.id}" onchange="updateComplaint(${c.id})">
              <option value="open" ${c.status === 'open' ? 'selected' : ''}>Open</option>
              <option value="in_progress" ${c.status === 'in_progress' ? 'selected' : ''}>In Progress</option>
              <option value="resolved" ${c.status === 'resolved' ? 'selected' : ''}>Resolved</option>
            </select>
          </div>
          <div class="mb-3">
            <label class="form-label small" for="assignee-${c.id}">Assign To</label>
            <select class="form-select" id="assignee-${c.id}" onchange="updateComplaint(${c.id}, true)">
              <option value="">-- Unassigned --</option>
            </select>
          </div>
          <button class="btn btn-primary btn-sm w-100" onclick="updateComplaint(${c.id})">
            <i class="fas fa-save me-1"></i> Save Changes
          </button>
          ` : '<p class="text-muted small">You can view but not edit this complaint.</p>'}
        </div>
      </div>
    `;

    if (canEdit) {
      loadAssignees(c.id, c.assigned_to);
    }
  } catch (e) {
    console.error('Error loading complaint details:', e);
    container.innerHTML = '<div class="text-danger">Failed to load details</div>';
  }
}

// Load available assignees
async function loadAssignees(complaintId, currentAssigneeId) {
  const select = document.getElementById(`assignee-${complaintId}`);
  if (!select) return;

  select.disabled = true;
  select.replaceChildren(new Option('Loading members?', ''));
  try {
    const res = await api.get('/auth/users/');
    const payload = await res.json();
    const users = payload.data ?? payload.results;
    if (!res.ok || !Array.isArray(users)) throw new Error('Members unavailable');
    const society = auth.getUser()?.society;
    select.replaceChildren(new Option('-- Unassigned --', ''));
    for (const user of users) {
      if (!['admin', 'secretary', 'treasurer', 'committee'].includes(user.role)) continue;
      if (!user.is_active || !user.is_approved || String(user.society) !== String(society)) continue;
      select.add(new Option(`${user.full_name || user.email} (${user.role})`, user.id));
    }
    if (currentAssigneeId && !Array.from(select.options).some(o => o.value === String(currentAssigneeId))) {
      select.add(new Option('Current assignee (unavailable)', currentAssigneeId));
    }
    select.value = String(currentAssigneeId ?? '');
    select.disabled = select.options.length === 1;
    if (select.disabled) select.options[0].text = 'No eligible members';
  } catch {
    select.replaceChildren(new Option('Could not load members', ''));
  }
}

// Update complaint (status, assignee)
async function updateComplaint(complaintId, assigning = false) {
  const statusSelect = document.getElementById(`status-${complaintId}`);
  const assigneeSelect = document.getElementById(`assignee-${complaintId}`);
  
  if (!statusSelect) {
    showToast('Status element not found', 'error');
    return;
  }
  
  const status = statusSelect?.value;
  const assignee = assigneeSelect?.value;

  console.log('[COMPLAINT] Updating complaint:', complaintId, 'status:', status, 'assignee:', assignee);

  try {
    const changes = {status};
    if (assigning && !assigneeSelect.disabled) changes.assigned_to = assignee || null;
    const res = await api.patch(`/complaints/${complaintId}/`, changes);
    console.log('[COMPLAINT] PATCH response status:', res.status);
    const data = await res.json();
    console.log('[COMPLAINT] PATCH response data:', data);
    
    if (res.ok && data.success) {
      showToast('Complaint updated successfully', 'success');
      // Refresh the complaints list
      loadComplaints(
        document.getElementById('complaint-status').value,
        document.getElementById('complaint-priority').value,
        document.getElementById('complaint-category').value
      );
    } else {
      showToast(data.message || 'Failed to update complaint', 'error');
    }
  } catch (e) {
    console.error('Error updating complaint:', e);
    showToast('Failed to update complaint: ' + e.message, 'error');
  }
}

// Add note to complaint
async function addComplaintNote(complaintId) {
  console.log('[NOTES] addComplaintNote called with ID:', complaintId, 'Type:', typeof complaintId);
  
  complaintId = parseInt(complaintId);
  console.log('[NOTES] Parsed ID:', complaintId, 'IsNaN:', isNaN(complaintId));
  
  if (!complaintId || isNaN(complaintId)) {
    showToast('Invalid complaint ID', 'error');
    return;
  }
  
  const input = document.getElementById(`note-input-${complaintId}`);
  console.log('[NOTES] Input element found:', !!input);
  
  if (!input) {
    console.error('[NOTES] Input element not found for ID:', `note-input-${complaintId}`);
    showToast('Input field not found', 'error');
    return;
  }
  
  const note = input.value.trim();
  console.log('[NOTES] Note value:', note);
  
  if (!note) {
    showToast('Please enter a note', 'error');
    return;
  }

  console.log('[NOTES] Adding note to complaint ID:', complaintId);

  const btn = input.nextElementSibling;
  const originalBtnText = btn ? btn.innerHTML : '';
  if (btn) btn.disabled = true;

  try {
    const url = `/complaints/${complaintId}/notes/`;
    console.log('[NOTES] Full URL:', window.location.origin + '/api' + url);
    console.log('[NOTES] Request body:', JSON.stringify({ note: note }));
    
    const res = await api.post(url, { note: note });
    console.log('[NOTES] Response status:', res.status);
    
    const responseText = await res.text();
    console.log('[NOTES] Response text:', responseText);
    
    if (!res.ok) {
      console.error('[NOTES] Error response:', responseText);
      try {
        const errorData = JSON.parse(responseText);
        showToast(errorData.message || 'Server error: ' + res.status, 'error');
      } catch {
        showToast('Server error: ' + res.status + ' - ' + responseText, 'error');
      }
      return;
    }
    
    const data = JSON.parse(responseText);
    console.log('[NOTES] Response data:', data);
    
    if (data.success) {
      showToast('Note added successfully', 'success');
      input.value = '';
      loadComplaintDetails(complaintId);
    } else {
      showToast(data.message || 'Failed to add note', 'error');
    }
  } catch (e) {
    console.error('[NOTES] Exception:', e.name, e.message, e.stack);
    showToast('Failed to add note: ' + e.message, 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

// Make function globally available
window.addComplaintNote = addComplaintNote;

// Notices
async function loadNotices() {
  const tbody = document.getElementById('notices-tbody');
  tbody.innerHTML = '<tr><td colspan="6" class="text-center py-4"><div class="spinner"></div></td></tr>';
  
  try {
    const res = await api.get('/notices/');
    const data = await res.json();
    const notices = data.results || [];
    
    console.log('[NOTICES] Loaded:', notices.length);
    
    if (notices.length === 0) {
      setCommitteeState({
        notices,
        upcomingMeetingText: deriveUpcomingMeetingText(notices),
        errors: { notices: null }
      });

      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted py-4"><div class="empty-state"><i class="fas fa-bullhorn empty-state-icon"></i><h4>No Notices</h4><p>Post your first notice</p></div></td></tr>';
      return;
    }

    setCommitteeState({
      notices,
      upcomingMeetingText: deriveUpcomingMeetingText(notices),
      errors: { notices: null }
    });

    tbody.innerHTML = notices.map(n => `
      <tr class="${n.is_pinned ? 'pinned-notice' : ''}">
        <td data-label="Details">
          <button class="btn btn-sm btn-outline-primary toggle-notice" aria-label="Toggle notice body" onclick="toggleNoticeBody(${n.id})">
            <i class="fas fa-chevron-right" id="toggle-icon-${n.id}"></i>
          </button>
        </td>
        <td data-label="Title">${n.title}</td>
        <td data-label="Body">
          <div id="notice-body-${n.id}" class="notice-body collapsed">
            ${n.body}
          </div>
        </td>
        <td data-label="Status">${n.is_pinned ? '<span class="badge bg-warning"><i class="fas fa-thumbtack me-1"></i>Pinned</span>' : '-'}</td>
        <td data-label="Expires">${n.expires_at ? '<span class="badge ' + (new Date(n.expires_at) < new Date() ? 'bg-danger' : 'bg-info') + '">' + formatDate(n.expires_at) + '</span>' : '<span class="text-muted">No expiry</span>'}</td>
        <td data-label="Created">${formatDate(n.created_at)}</td>
        <td data-label="Actions">
          <button class="btn btn-sm btn-primary me-1" aria-label="Edit notice" onclick="openEditNoticeModal(${n.id}, '${n.title.replace(/'/g, "\\'")}', '${n.body.replace(/'/g, "\\'").replace(/\n/g, "\\n")}', ${n.is_pinned}, '${n.expires_at || ''}')">
            <i class="fas fa-edit"></i>
          </button>
          <button class="btn btn-sm btn-danger" aria-label="Delete notice" onclick="deleteNotice(${n.id})">
            <i class="fas fa-trash"></i>
          </button>
        </td>
      </tr>
    `).join('');
  } catch (e) {
    console.error('[NOTICES] Error:', e);
    setCommitteeState({
      notices: [],
      upcomingMeetingText: 'No meetings scheduled',
      errors: { notices: e.message || 'Failed to load notices' }
    });
    tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger py-4">Failed to load notices</td></tr>';
  }
}

// Toggle notice body expand/collapse
function toggleNoticeBody(noticeId) {
  const bodyEl = document.getElementById(`notice-body-${noticeId}`);
  const iconEl = document.getElementById(`toggle-icon-${noticeId}`);
  
  if (bodyEl && iconEl) {
    bodyEl.classList.toggle('collapsed');
    iconEl.classList.toggle('fa-rotate-90');
  }
}

async function postNotice() {
  console.log('[NOTICE] postNotice called');
  const title = document.getElementById('notice-title').value.trim();
  const body = document.getElementById('notice-body').value.trim();
  const isPinned = document.getElementById('notice-pinned').checked;
  const expiresAtInput = document.getElementById('notice-expires').value;
  
  console.log('[NOTICE] Form values - title:', title, 'body:', body, 'isPinned:', isPinned, 'expiresAt:', expiresAtInput);
  
  if (!title) {
    showToast('Please enter a title', 'error');
    return;
  }
  if (!body) {
    showToast('Please enter the notice body', 'error');
    return;
  }
  
  const data = {
    title: title,
    body: body,
    is_pinned: isPinned
  };
  
  // Convert datetime-local to ISO format for Django
  if (expiresAtInput) {
    const date = new Date(expiresAtInput);
    data.expires_at = date.toISOString();
  }

  console.log('[NOTICE] Posting notice:', data);
  
  const btn = document.querySelector('#noticeModal .btn-primary');
  console.log('[NOTICE] Post button found:', !!btn);
  if (btn) setButtonLoading(btn, true);

  try {
    console.log('[NOTICE] Making API call to /notices/create/');
    const res = await api.post('/notices/create/', data);
    console.log('[NOTICE] API response status:', res.status);
    const result = await res.json();
    console.log('[NOTICE] Response:', result);
    
    if (result.success) {
      showToast('Notice posted successfully', 'success');
      bootstrap.Modal.getInstance(document.getElementById('noticeModal')).hide();
      document.getElementById('notice-title').value = '';
      document.getElementById('notice-body').value = '';
      document.getElementById('notice-pinned').checked = false;
      document.getElementById('notice-expires').value = '';
      loadNotices();
    } else {
      showToast(result.message || 'Failed to post notice', 'error');
    }
  } catch (e) {
    console.error('[NOTICE] Error:', e);
    showToast('Error posting notice', 'error');
  }
  
  if (btn) setButtonLoading(btn, false);
}

async function deleteNotice(id) {
  if (!confirm('Delete this notice?')) return;
  
  try {
    const res = await api.delete('/notices/' + id + '/');
    if (res.ok) {
      showToast('Notice deleted', 'success');
      loadNotices();
    }
  } catch (e) {
    showToast('Error deleting notice', 'error');
  }
}

function openEditNoticeModal(id, title, body, isPinned, expiresAt) {
  document.getElementById('edit-notice-id').value = id;
  document.getElementById('edit-notice-title').value = title;
  document.getElementById('edit-notice-body').value = body;
  document.getElementById('edit-notice-pinned').checked = isPinned;
  document.getElementById('edit-notice-expires').value = expiresAt ? expiresAt.slice(0, 16) : '';
  
  const modal = new bootstrap.Modal(document.getElementById('editNoticeModal'));
  modal.show();
}

async function updateNotice() {
  const id = document.getElementById('edit-notice-id').value;
  const title = document.getElementById('edit-notice-title').value.trim();
  const body = document.getElementById('edit-notice-body').value.trim();
  const isPinned = document.getElementById('edit-notice-pinned').checked;
  const expiresAtInput = document.getElementById('edit-notice-expires').value;
  
  if (!title) {
    showToast('Please enter a title', 'error');
    return;
  }
  if (!body) {
    showToast('Please enter the notice body', 'error');
    return;
  }
  
  const data = {
    title: title,
    body: body,
    is_pinned: isPinned
  };
  
  if (expiresAtInput) {
    const date = new Date(expiresAtInput);
    data.expires_at = date.toISOString();
  }
  
  console.log('[NOTICE] Updating notice:', id, data);
  
  const btn = document.querySelector('#editNoticeModal .btn-primary');
  if (btn) setButtonLoading(btn, true);

  try {
    const res = await api.put('/notices/' + id + '/update/', data);
    const result = await res.json();
    console.log('[NOTICE] Update response:', result);
    
    if (result.id || res.ok) {
      showToast('Notice updated successfully', 'success');
      bootstrap.Modal.getInstance(document.getElementById('editNoticeModal')).hide();
      loadNotices();
    } else {
      showToast(result.message || 'Failed to update notice', 'error');
    }
  } catch (e) {
    console.error('[NOTICE] Update error:', e);
    showToast('Error updating notice', 'error');
  }
  
  if (btn) setButtonLoading(btn, false);
}

// Maintenance
let maintenanceRequest = 0;
let loadedMonth = null;
async function loadMaintenance() {
  const request = ++maintenanceRequest;
  loadedMonth = null;
  document.getElementById('save-maintenance-btn').disabled = true;
  const month = document.getElementById('maintenance-month')?.value;
  const tbody = document.getElementById('maintenance-tbody');
  
  if (!month) {
    tbody.innerHTML = '<tr><td colspan="2" class="text-center text-muted py-4">Please select a month first</td></tr>';
    return;
  }
  
  tbody.innerHTML = '<tr><td colspan="2" class="text-center py-4"><div class="spinner"></div></td></tr>';
  
  // Clear inputs first
  const inputIds = ['maintenance-staff-salaries', 'maintenance-lift-amc', 'maintenance-generator-fuel', 'maintenance-water-charges', 'maintenance-sinking-fund', 'maintenance-garden'];
  inputIds.forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  
  try {
    const res = await api.get('/finance/maintenance/' + month + '/');
    const data = await res.json();
    if (request !== maintenanceRequest) return;
    if (!res.ok || !data.success) throw new Error('Cannot load this month');
    loadedMonth = month;
    document.getElementById('save-maintenance-btn').disabled = false;

    if (data.success && data.data && data.data.breakdown && data.data.breakdown.length > 0) {
      const breakdownMap = {};
      data.data.breakdown.forEach(b => {
        breakdownMap[b.category] = b.amount;
      });
      
      const total = data.data.total || 0;
      
      const categoryToInput = {
        'Staff Salaries': 'maintenance-staff-salaries',
        'Lift AMC': 'maintenance-lift-amc',
        'Generator Fuel': 'maintenance-generator-fuel',
        'Water Charges': 'maintenance-water-charges',
        'Sinking Fund': 'maintenance-sinking-fund',
        'Garden': 'maintenance-garden'
      };
      
      Object.keys(categoryToInput).forEach(cat => {
        const inputId = categoryToInput[cat];
        const el = document.getElementById(inputId);
        if (el && breakdownMap[cat] !== undefined) {
          el.value = breakdownMap[cat];
        }
      });
      
      tbody.innerHTML = data.data.breakdown.map(b => `
        <tr><td>${b.category}</td><td>₹${b.amount.toLocaleString()}</td></tr>
      `).join('') + `<tr class="table-primary"><td><strong>Total</strong></td><td><strong>₹${total.toLocaleString()}</strong></td></tr>`;
      
      const totalEl = document.getElementById('maintenance-total');
      if (totalEl) totalEl.textContent = '₹' + total.toLocaleString();

      const aiCard = document.getElementById('maintenance-ai');
      if (aiCard && data.data.ai_summary) {
        aiCard.style.display = 'block';
        document.getElementById('maintenance-ai-text').textContent = data.data.ai_summary;
      }
    } else {
      tbody.innerHTML = '<tr><td colspan="2" class="text-center text-muted py-4">No maintenance data for this month</td></tr>';
      
      const totalEl = document.getElementById('maintenance-total');
      if (totalEl) totalEl.textContent = '₹0';
      
      const aiCard = document.getElementById('maintenance-ai');
      if (aiCard) {
        aiCard.style.display = 'block';
        document.getElementById('maintenance-ai-text').textContent = `Total maintenance for ${month || 'selected month'}: ₹0. No expenses recorded.`;
      }
      
      const inputIds = ['maintenance-staff-salaries', 'maintenance-lift-amc', 'maintenance-generator-fuel', 'maintenance-water-charges', 'maintenance-sinking-fund', 'maintenance-garden'];
      inputIds.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = '';
      });
    }
  } catch (e) {
    if (request !== maintenanceRequest) return;
    console.error('Maintenance load error:', e);
    tbody.innerHTML = '<tr><td colspan="2" class="text-center text-danger py-4">Failed to load maintenance data</td></tr>';
    
    const totalEl = document.getElementById('maintenance-total');
    if (totalEl) totalEl.textContent = '₹0';
    
    const aiCard = document.getElementById('maintenance-ai');
    if (aiCard) {
      aiCard.style.display = 'none';
    }
  }
}

document.getElementById('maintenance-month')?.addEventListener('change', loadMaintenance);

document.getElementById('maintenance-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  
  const month = document.getElementById('maintenance-month')?.value;
  if (!month) {
    showToast('Please select a month first', 'error');
    return;
  }
  
  if (loadedMonth !== month) {
    showToast('Wait for this month to load before saving.', 'error');
    return;
  }
  const data = {
    month: month,
    staff_salaries: parseFloat(document.getElementById('maintenance-staff-salaries')?.value) || 0,
    lift_amc: parseFloat(document.getElementById('maintenance-lift-amc')?.value) || 0,
    generator_fuel: parseFloat(document.getElementById('maintenance-generator-fuel')?.value) || 0,
    water_charges: parseFloat(document.getElementById('maintenance-water-charges')?.value) || 0,
    sinking_fund: parseFloat(document.getElementById('maintenance-sinking-fund')?.value) || 0,
    garden: parseFloat(document.getElementById('maintenance-garden')?.value) || 0
  };
  
  const btn = document.getElementById('save-maintenance-btn');
  if (btn) setButtonLoading(btn, true);
  
  try {
    const res = await api.post('/finance/maintenance/save/', data);
    const result = await res.json();
    
    if (result.success) {
      showToast(result.message || 'Maintenance saved successfully', 'success');
      await loadMaintenance();
      loadDashboard();
      if (typeof loadDues === 'function') {
        loadDues();
      }
    } else {
      showToast(result.message || 'Failed to save maintenance', 'error');
    }
  } catch (e) {
    console.error('Maintenance save error:', e);
    showToast('Error saving maintenance: ' + e.message, 'error');
  }
  
  if (btn) {
    setButtonLoading(btn, false);
    btn.disabled = !loadedMonth;
  }
});

// Dues
let duesPageNumber = 1;
let duesRequest = 0;
async function loadDues(page = 1) {
  const request = ++duesRequest;
  const month = document.getElementById('dues-month').value;
  const size = Number(document.getElementById('dues-page-size').value);
  const search = document.getElementById('dues-search').value.trim();
  const tbody = document.getElementById('dues-tbody');
  const previous = document.getElementById('dues-prev');
  const next = document.getElementById('dues-next');
  const range = document.getElementById('dues-range');
  previous.disabled = next.disabled = true;
  range.textContent = '';
  tbody.innerHTML = '<tr><td colspan="8" class="text-center py-4">Loading?</td></tr>';
  try {
    const params = new URLSearchParams({month, page, page_size: size, search});
    const res = await api.get('/finance/dues/?' + params);
    const data = await res.json();
    if (request !== duesRequest) return;
    if (res.status === 404 && page > 1) return loadDues(1);
    if (!res.ok || !Array.isArray(data.results)) throw new Error('Dues unavailable');
    const dues = data.results;
    duesPageNumber = page;
    previous.disabled = !data.previous;
    next.disabled = !data.next;
    const offset = (page - 1) * size;
    range.textContent = data.count ? `${offset + 1}?${offset + dues.length} of ${data.count}` : '0 records';

    if (dues.length === 0) {
      tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted py-4">No dues found for selected month</td></tr>';
      return;
    }

    tbody.innerHTML = dues.map(d => `
      <tr>
        <td data-label="Month">${d.month ? new Date(d.month).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' }) : '-'}</td>
        <td data-label="Flat">${d.flat_no || '-'}</td>
        <td data-label="Resident">${d.resident_name || '-'}</td>
        <td data-label="Amount">₹${d.amount}</td>
        <td data-label="Status">${d.is_paid ? '<span class="badge badge-success">Paid</span>' : '<span class="badge badge-danger">Unpaid</span>'}</td>
        <td data-label="Paid at">${d.paid_at ? formatDate(d.paid_at) : '-'}</td>
        <td data-label="Reference">${d.payment_ref || '-'}</td>
        <td data-label="Actions">${!d.is_paid ? `<button class="btn btn-sm btn-success" onclick="markPaid(${d.id})"><i class="fas fa-check"></i> Mark Paid</button>` : '-'}</td>
      </tr>
    `).join('');
  } catch (e) {
    if (request !== duesRequest) return;
    console.error('Dues load error:', e);
    tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">Failed to load dues</td></tr>';
  }
}

document.getElementById('dues-month')?.addEventListener('change', () => loadDues());
document.getElementById('dues-page-size')?.addEventListener('change', () => loadDues());
document.getElementById('dues-prev')?.addEventListener('click', () => loadDues(duesPageNumber - 1));
document.getElementById('dues-next')?.addEventListener('click', () => loadDues(duesPageNumber + 1));
let duesSearchTimer;
document.getElementById('dues-search')?.addEventListener('input', () => {
  clearTimeout(duesSearchTimer);
  duesSearchTimer = setTimeout(() => loadDues(), 250);
});

async function markPaid(dueId) {
  const ref = prompt('Enter payment reference:');
  if (!ref) return;
  
  try {
    const res = await api.put('/finance/dues/' + dueId + '/mark-paid/', { payment_ref: ref });
    const result = await res.json();
    if (result.success) {
      showToast('Marked as paid', 'success');
      loadDues(duesPageNumber);
      loadDashboard();
    } else {
      showToast(result.message || 'Failed to mark paid', 'error');
    }
  } catch (e) {
    showToast('Error marking as paid', 'error');
  }
}

// Bookings
async function loadBookings() {
  const tbody = document.getElementById('bookings-tbody');
  tbody.innerHTML = '<tr><td colspan="8" class="text-center py-4"><div class="spinner"></div></td></tr>';
  
  // Build query params
  const serviceFilter = document.getElementById('booking-service-filter')?.value;
  const dateFilter = document.getElementById('booking-date-filter')?.value;
  
  let url = '/services/bookings/';
  const params = [];
  if (serviceFilter) params.push(`service=${serviceFilter}`);
  if (dateFilter) params.push(`date=${dateFilter}`);
  if (params.length) url += '?' + params.join('&');
  
  // Load services for filter dropdown if not loaded
  const serviceSelect = document.getElementById('booking-service-filter');
  if (serviceSelect && serviceSelect.options.length <= 1) {
    try {
      const servicesRes = await api.get('/services/');
      const servicesData = await servicesRes.json();
      const services = servicesData.results || [];
      services.forEach(s => {
        const option = document.createElement('option');
        option.value = s.id;
        option.textContent = s.name + (s.society ? ' (' + s.society.name + ')' : '');
        serviceSelect.appendChild(option);
      });
    } catch (e) {
      console.error('Failed to load services:', e);
    }
  }
  
  try {
    const res = await api.get(url);
    const data = await res.json();
    console.log('[BOOKINGS] Load response:', data);
    const bookings = data.results || [];
    
    if (bookings.length === 0) {
      tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted py-4">No bookings found</td></tr>';
      return;
    }

    const statusBadgeClass = {
      'pending': 'warning',
      'confirmed': 'primary',
      'informed': 'info',
      'completed': 'success',
      'cancelled': 'danger'
    };

    tbody.innerHTML = bookings.map(b => `
      <tr>
        <td data-label="Service">${b.service_name}</td>
        <td data-label="Date">${b.slot_date}</td>
        <td data-label="Time">${b.start_time} - ${b.end_time}</td>
        <td data-label="Resident">${b.resident_name || '-'}</td>
        <td data-label="Flat">${b.resident_wing ? b.resident_wing + '-' : ''}${b.resident_flat || '-'}</td>
        <td data-label="Phone">${b.resident_phone ? `<a href="tel:${b.resident_phone}" class="btn btn-sm btn-outline-primary"><i class="fas fa-phone"></i> ${b.resident_phone}</a>` : '-'}</td>
        <td data-label="Status"><span class="badge bg-${statusBadgeClass[b.status] || 'secondary'}">${b.status}</span></td>
        <td data-label="Actions">
          ${b.status === 'confirmed' ? `<button class="btn btn-sm btn-info" onclick="updateBookingStatus(${b.id}, 'informed')"><i class="fas fa-bell"></i> Inform</button>` : ''}
          ${b.status === 'informed' ? `<button class="btn btn-sm btn-success" onclick="updateBookingStatus(${b.id}, 'completed')"><i class="fas fa-check"></i> Complete</button>` : ''}
        </td>
      </tr>
    `).join('');
  } catch (e) {
    console.error('Bookings load error:', e);
    tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">Failed to load bookings</td></tr>';
  }
}

async function updateBookingStatus(bookingId, newStatus) {
  try {
    const res = await api.patch(`/services/bookings/${bookingId}/`, { status: newStatus });
    const result = await res.json();
    if (result.success) {
      showToast('Booking status updated', 'success');
      loadBookings();
    } else {
      showToast(result.message || 'Failed to update status', 'error');
    }
  } catch (e) {
    console.error('Status update error:', e);
    showToast('Error updating status', 'error');
  }
}

// Services
async function loadServices() {
  const tbody = document.getElementById('services-tbody');
  tbody.innerHTML = '<tr><td colspan="8" class="text-center py-4"><div class="spinner"></div></td></tr>';
  
  try {
    const res = await api.get('/services/');
    const data = await res.json();
    const services = data.results || [];
    
    if (services.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="8" class="text-center text-muted py-4">
            <div class="empty-state">
              <i class="fas fa-tools empty-state-icon"></i>
              <h4>No Services</h4>
              <p>Add your first service to get started</p>
            </div>
          </td>
        </tr>
      `;
      return;
    }
    
tbody.innerHTML = services.map(s => {
      const serviceName = s.name || 'N/A';
      const vendorName = s.vendor_name || '-';
      const vendorPhone = s.vendor_phone || '-';
      const price = s.price_per_slot || 0;
      const isActive = s.is_active;
      const updatedAt = s.updated_at;
      const updatedByName = s.updated_by_name;
      
      const statusBadge = `<span class="badge badge-${isActive ? 'success' : 'secondary'}">${isActive ? 'Active' : 'Inactive'}</span>`;
      
      const lastModified = updatedAt && updatedAt !== null && updatedAt !== '' ? 
        new Date(updatedAt).toLocaleDateString('en-IN', {
          day: '2-digit',
          month: 'short',
          year: 'numeric'
        }) : 'Never';
      
      const modifiedBy = updatedByName && updatedByName !== null && updatedByName !== '' ? '<br>' + updatedByName : '';
      
      return `
        <tr data-service-id="${s.id}">
          <td data-label="Select" style="width: 40px;" class="text-center">
            <input type="checkbox" class="service-checkbox" aria-label="Select service" value="${s.id}">
          </td>
          <td data-label="Service">
            <div class="d-flex align-items-center gap-2">
              <div class="avatar avatar-sm" style="background: var(--brand-light); color: var(--brand-primary);">
                <i class="fas fa-tools"></i>
              </div>
              <strong>${serviceName}</strong>
            </div>
          </td>
          <td data-label="Vendor">${vendorName}</td>
          <td data-label="Phone">${vendorPhone}</td>
          <td data-label="Price">₹${price}</td>
          <td data-label="Status">${statusBadge}</td>
          <td data-label="Last modified">
            <small class="text-muted">
              ${lastModified}${modifiedBy}
            </small>
          </td>
          <td data-label="Actions">
            <button class="btn btn-sm btn-outline-primary edit-btn" onclick="editService(${s.id})" data-service-id="${s.id}" title="Edit Service">
              <i class="fas fa-edit"></i> Edit
            </button>
          </td>
        </tr>
      `;
    }).join('');
    
    // Reset select-all checkbox
    if (document.getElementById('select-all-services')) {
      document.getElementById('select-all-services').checked = false;
    }
    
    // Update bulk action buttons
    updateBulkActions();
  } catch (e) {
    console.error('Services load error:', e);
    tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">Failed to load services</td></tr>';
  }
}

async function saveService() {
  // Client-side validation
  const name = document.getElementById('service-name').value.trim();
  const price = document.getElementById('service-price').value;
  
  if (!name) {
    showToast('Service name is required', 'error');
    document.getElementById('service-name').focus();
    return;
  }
  
  if (!price || parseFloat(price) < 0) {
    showToast('Please enter a valid price', 'error');
    document.getElementById('service-price').focus();
    return;
  }
  
  const serviceId = document.getElementById('service-id')?.value;
  const isActive = document.getElementById('service-active').checked;
  
  // Confirmation for deactivation
  if (serviceId && !isActive) {
    if (!confirm('Are you sure you want to deactivate this service? Residents will no longer be able to book it.')) {
      return;
    }
  }
  
  const data = {
    name: name,
    description: document.getElementById('service-desc').value.trim(),
    vendor_name: document.getElementById('service-vendor').value.trim(),
    vendor_phone: document.getElementById('service-phone').value.trim(),
    price_per_slot: parseFloat(price),
    is_active: isActive
  };
  
  const btn = document.querySelector('#serviceModal .btn-primary');
  setButtonLoading(btn, true);
  
  try {
    let res, result;
    
    if (serviceId) {
      // Update existing service
      res = await api.put(`/services/${serviceId}/update/`, data);
      result = await res.json();
      
      if (res.ok && result.success) {
        showToast('Service updated successfully', 'success');
      } else {
        showToast(result.message || 'Failed to update service', 'error');
      }
    } else {
      // Create new service
      res = await api.post('/services/create/', data);
      result = await res.json();
      
      if (res.ok && result.success) {
        showToast('Service created successfully', 'success');
      } else {
        showToast(result.message || 'Failed to create service', 'error');
      }
    }
    
    if (res.ok && result.success) {
      bootstrap.Modal.getInstance(document.getElementById('serviceModal')).hide();
      document.getElementById('service-form').reset();
      document.getElementById('service-id')?.remove();
      loadServices();
    }
  } catch (e) {
    showToast('Error saving service', 'error');
  }
  
  setButtonLoading(btn, false);
}

async function loadServicesForSlots() {
  const select = document.getElementById('slot-service');
  if (!select) return;
  
  try {
    const res = await api.get('/services/');
    const data = await res.json();
    const services = data.results || [];
    
    select.innerHTML = '<option value="">Choose a service...</option>' +
      services.map(s => `<option value="${s.id}">${s.name}</option>`).join('');
  } catch (e) {
    console.error('Error loading services for slots:', e);
  }
}

async function generateSlots() {
  const serviceId = document.getElementById('slot-service').value;
  const startDate = document.getElementById('slot-start-date').value;
  const endDate = document.getElementById('slot-end-date').value;
  const startTime = document.getElementById('slot-start-time').value || '09:00';
  const endTime = document.getElementById('slot-end-time').value || '18:00';
  
  if (!serviceId || !startDate || !endDate) {
    showToast('Please fill all required fields', 'error');
    return;
  }
  
  const btn = document.querySelector('#generateSlotsModal .btn-primary');
  setButtonLoading(btn, true);
  
  try {
    const res = await api.post('/services/generate-slots/', {
      service_id: serviceId,
      start_date: startDate,
      end_date: endDate,
      start_time: startTime,
      end_time: endTime
    });
    const result = await res.json();
    
    if (res.ok && result.success) {
      showToast(result.message, 'success');
      bootstrap.Modal.getInstance(document.getElementById('generateSlotsModal')).hide();
      document.getElementById('generate-slots-form').reset();
    } else {
      showToast(result.message || 'Failed to generate slots', 'error');
    }
  } catch (e) {
    showToast('Error generating slots', 'error');
  }
  
  setButtonLoading(btn, false);
}

document.getElementById('generateSlotsModal')?.addEventListener('show.bs.modal', function() {
  loadServicesForSlots();
  
  const today = new Date().toISOString().split('T')[0];
  document.getElementById('slot-start-date').min = today;
  document.getElementById('slot-end-date').min = today;
});

async function editService(serviceId) {
  console.log('[COMMITTEE] editService called with ID:', serviceId);
  
  // Show loading on the button
  const editBtn = document.querySelector(`.edit-btn[data-service-id="${serviceId}"]`);
  if (editBtn) {
    editBtn.disabled = true;
    editBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
  }
  
  try {
    const res = await api.get(`/services/${serviceId}/`);
    if (!res.ok) {
      console.error('[COMMITTEE] API error:', res.status, res.statusText);
      showToast('Failed to load service details', 'error');
      return;
    }
    const data = await res.json();
    console.log('[COMMITTEE] Service data received:', data);
    
    if (data && data.id) {
      // Set service ID in hidden field
      let idField = document.getElementById('service-id');
      if (!idField) {
        idField = document.createElement('input');
        idField.type = 'hidden';
        idField.id = 'service-id';
        document.getElementById('service-form').appendChild(idField);
      }
      idField.value = serviceId;
      
      // Populate form fields
      document.getElementById('service-name').value = data.name || '';
      document.getElementById('service-desc').value = data.description || '';
      document.getElementById('service-vendor').value = data.vendor_name || '';
      document.getElementById('service-phone').value = data.vendor_phone || '';
      document.getElementById('service-price').value = data.price_per_slot || '0';
      document.getElementById('service-active').checked = data.is_active !== false;
      
      // Update modal title
      document.querySelector('#serviceModal .modal-title').innerHTML = '<i class="fas fa-edit me-2"></i>Edit Service';
      document.querySelector('#serviceModal .btn-primary').innerHTML = '<i class="fas fa-save me-2"></i>Update Service';
      
      // Show modal
      const modalElement = document.getElementById('serviceModal');
      const modal = new bootstrap.Modal(modalElement);
      modal.show();
      console.log('[COMMITTEE] Modal shown successfully');
    } else {
      console.error('[COMMITTEE] Invalid service data:', data);
      showToast('Failed to load service details', 'error');
    }
  } catch (e) {
    console.error('[COMMITTEE] Error loading service:', e);
    showToast('Failed to load service details', 'error');
  } finally {
    // Reset button
    if (editBtn) {
      editBtn.disabled = false;
      editBtn.innerHTML = '<i class="fas fa-edit"></i>';
    }
  }
}

// Reset service form when modal closes
document.getElementById('serviceModal')?.addEventListener('hidden.bs.modal', function() {
  const idField = document.getElementById('service-id');
  if (idField) idField.remove();
  if (document.getElementById('service-form')) {
    document.getElementById('service-form').reset();
  }
  if (document.querySelector('#serviceModal .modal-title')) {
    document.querySelector('#serviceModal .modal-title').innerHTML = '<i class="fas fa-tools me-2"></i>Add New Service';
  }
  if (document.querySelector('#serviceModal .btn-primary')) {
    document.querySelector('#serviceModal .btn-primary').innerHTML = '<i class="fas fa-save me-2"></i>Save Service';
  }
  if (document.getElementById('service-active')) {
    document.getElementById('service-active').checked = true;
  }
});

// Services search and filter
document.getElementById('service-search')?.addEventListener('input', filterServices);
document.getElementById('service-status-filter')?.addEventListener('change', filterServices);
document.getElementById('clear-filters')?.addEventListener('click', clearServiceFilters);

// Select all checkbox
document.getElementById('select-all-services')?.addEventListener('change', function() {
  const checkboxes = document.querySelectorAll('.service-checkbox');
  checkboxes.forEach(cb => cb.checked = this.checked);
  updateBulkActions();
});

// Individual checkboxes
document.addEventListener('change', function(e) {
  if (e.target.classList.contains('service-checkbox')) {
    updateBulkActions();
  }
});

// Bulk actions
document.getElementById('bulk-delete-btn')?.addEventListener('click', bulkDeleteServices);
document.getElementById('bulk-activate-btn')?.addEventListener('click', () => bulkUpdateServices(true));
document.getElementById('bulk-deactivate-btn')?.addEventListener('click', () => bulkUpdateServices(false));

// Keyboard shortcuts
document.addEventListener('keydown', function(e) {
  if (e.ctrlKey && e.key === 'e') {
    e.preventDefault();
    const selectedRow = document.querySelector('#services-table tbody tr.selected');
    if (selectedRow) {
      const serviceId = selectedRow.dataset.serviceId;
      if (serviceId) editService(serviceId);
    }
  }
});

// Row selection for keyboard shortcuts (but don't interfere with checkboxes)
document.addEventListener('click', function(e) {
  // Don't select row if clicking on checkbox
  if (e.target.classList.contains('service-checkbox')) return;
  
  const row = e.target.closest('#services-table tbody tr');
  if (row) {
    document.querySelectorAll('#services-table tbody tr').forEach(r => r.classList.remove('selected'));
    row.classList.add('selected');
  }
});

function filterServices() {
  const searchInput = document.getElementById('service-search');
  const statusSelect = document.getElementById('service-status-filter');
  
  if (!searchInput || !statusSelect) return;
  
  const searchTerm = searchInput.value.toLowerCase();
  const statusFilter = statusSelect.value;
  const rows = document.querySelectorAll('#services-tbody tr[data-service-id]');
  
  rows.forEach(row => {
    // Cell indices: 0=checkbox, 1=service name, 2=vendor name, 3=vendor phone, 4=price, 5=status, 6=last modified, 7=actions
    const serviceName = row.cells[1]?.textContent?.toLowerCase() || '';
    const vendorName = row.cells[2]?.textContent?.toLowerCase() || '';
    const statusText = row.cells[5]?.textContent?.toLowerCase()?.trim() || '';
    const status = statusText.includes('active') ? 'active' : 'inactive';
    
    const matchesSearch = serviceName.includes(searchTerm) || vendorName.includes(searchTerm);
    const matchesStatus = !statusFilter || status === statusFilter;
    
    row.style.display = matchesSearch && matchesStatus ? '' : 'none';
  });
  
  // Update bulk action buttons after filtering
  updateBulkActions();
}

function clearServiceFilters() {
  if (document.getElementById('service-search')) document.getElementById('service-search').value = '';
  if (document.getElementById('service-status-filter')) document.getElementById('service-status-filter').value = '';
  filterServices();
}

function updateBulkActions() {
  // Only count checkboxes from visible rows
  const visibleRows = document.querySelectorAll('#services-tbody tr[data-service-id]:not([style*="display: none"])');
  const checkedBoxes = visibleRows.length > 0 
    ? document.querySelectorAll('#services-tbody tr[data-service-id]:not([style*="display: none"]) .service-checkbox:checked')
    : document.querySelectorAll('.service-checkbox:checked');
  
  const bulkDeleteBtn = document.getElementById('bulk-delete-btn');
  const bulkActivateBtn = document.getElementById('bulk-activate-btn');
  const bulkDeactivateBtn = document.getElementById('bulk-deactivate-btn');
  
  if (bulkDeleteBtn && bulkActivateBtn && bulkDeactivateBtn) {
    const hasSelection = checkedBoxes.length > 0;
    bulkDeleteBtn.disabled = !hasSelection;
    bulkActivateBtn.disabled = !hasSelection;
    bulkDeactivateBtn.disabled = !hasSelection;
    
    // Update button text with count
    const count = checkedBoxes.length;
    if (count > 0) {
      bulkDeleteBtn.innerHTML = `<i class="fas fa-trash me-2"></i>Delete Selected (${count})`;
      bulkActivateBtn.innerHTML = `<i class="fas fa-check me-2"></i>Activate Selected (${count})`;
      bulkDeactivateBtn.innerHTML = `<i class="fas fa-times me-2"></i>Deactivate Selected (${count})`;
    } else {
      bulkDeleteBtn.innerHTML = '<i class="fas fa-trash me-2"></i>Delete Selected';
      bulkActivateBtn.innerHTML = '<i class="fas fa-check me-2"></i>Activate Selected';
      bulkDeactivateBtn.innerHTML = '<i class="fas fa-times me-2"></i>Deactivate Selected';
    }
  }
}

async function bulkDeleteServices() {
  const checkedBoxes = document.querySelectorAll('.service-checkbox:checked');
  if (checkedBoxes.length === 0) {
    showToast('Please select at least one service', 'warning');
    return;
  }
  
  const serviceIds = Array.from(checkedBoxes).map(cb => cb.value);
  
  if (!confirm(`Are you sure you want to delete ${serviceIds.length} service(s)? This action cannot be undone.`)) {
    return;
  }
  
  const btn = document.getElementById('bulk-delete-btn');
  setButtonLoading(btn, true);
  
  try {
    const deletePromises = serviceIds.map(id => api.delete(`/services/${id}/delete/`));
    await Promise.all(deletePromises);
    showToast(`${serviceIds.length} service(s) deleted successfully`, 'success');
    loadServices();
  } catch (e) {
    console.error('Bulk delete error:', e);
    showToast('Failed to delete some services', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
}

async function bulkUpdateServices(activate) {
  const checkedBoxes = document.querySelectorAll('.service-checkbox:checked');
  if (checkedBoxes.length === 0) {
    showToast('Please select at least one service', 'warning');
    return;
  }
  
  const serviceIds = Array.from(checkedBoxes).map(cb => cb.value);
  const action = activate ? 'activate' : 'deactivate';
  const message = activate ? 'This will make the service available for residents.' : 'Residents will no longer be able to book this service.';
  
  if (!confirm(`Are you sure you want to ${action} ${serviceIds.length} service(s)?\n\n${message}`)) {
    return;
  }
  
  const btnId = activate ? 'bulk-activate-btn' : 'bulk-deactivate-btn';
  const btn = document.getElementById(btnId);
  setButtonLoading(btn, true);
  
  try {
    const updatePromises = serviceIds.map(id => 
      api.put(`/services/${id}/update/`, { is_active: activate })
    );
    const results = await Promise.all(updatePromises);
    
    // Check if all updates were successful
    const allSuccess = results.every(r => r.ok);
    if (allSuccess) {
      showToast(`${serviceIds.length} service(s) ${action}d successfully`, 'success');
      loadServices();
    } else {
      showToast('Some services could not be updated', 'warning');
      loadServices();
    }
  } catch (e) {
    console.error('Bulk update error:', e);
    showToast(`Failed to ${action} some services`, 'error');
  } finally {
    setButtonLoading(btn, false);
  }
}

// Export
window.switchTab = switchTab;
window.loadProfile = loadProfile;
window.loadAISummary = loadAISummary;
window.loadComplaints = loadComplaints;
window.loadNotices = loadNotices;
window.postNotice = postNotice;
window.deleteNotice = deleteNotice;
window.openEditNoticeModal = openEditNoticeModal;
window.updateNotice = updateNotice;
window.loadMaintenance = loadMaintenance;
window.loadDues = loadDues;
window.markPaid = markPaid;
window.loadBookings = loadBookings;
window.loadServices = loadServices;
window.saveService = saveService;
window.editService = editService;
window.filterServices = filterServices;
window.clearServiceFilters = clearServiceFilters;
window.updateBulkActions = updateBulkActions;
window.bulkDeleteServices = bulkDeleteServices;
window.bulkUpdateServices = bulkUpdateServices;
window.generateSlots = generateSlots;
window.editProfile = editProfile;
window.updateBookingStatus = updateBookingStatus;
window.loadComplaintDetails = loadComplaintDetails;
window.updateComplaint = updateComplaint;
window.addComplaintNote = addComplaintNote;
window.loadAssignees = loadAssignees;
window.exportResidentsReport = exportResidentsReport;

// ============================================
// Profile Management
// ============================================
async function loadProfile() {
  console.log('[COMMITTEE-PROFILE] Starting loadProfile...');
  
  try {
    // Fetch fresh profile data from API
    console.log('[COMMITTEE-PROFILE] Calling /auth/me/ API...');
    const res = await api.get('/auth/me/');
    console.log('[COMMITTEE-PROFILE] API Response status:', res.status);
    const result = await res.json();
    console.log('[COMMITTEE-PROFILE] API Response data:', result);
    
    let user = null;
    
    if (res.ok && result.success) {
      user = result.data;
      console.log('[COMMITTEE-PROFILE] Got user from API:', user);
      // Update localStorage with fresh data
      localStorage.setItem('panchayat_user', JSON.stringify(user));
    } else {
      // Fallback to cached data
      console.log('[COMMITTEE-PROFILE] API failed, using cached data');
      user = auth.getUser();
    }
    
    if (!user) {
      console.log('[COMMITTEE-PROFILE] No user found');
      return;
    }
    
    console.log('[COMMITTEE-PROFILE] User data:', user);
    
    // Get DOM elements
    const nameEl = document.getElementById('profile-name');
    const emailEl = document.getElementById('profile-email');
    const phoneEl = document.getElementById('profile-phone');
    const roleEl = document.getElementById('profile-role');
    const flatEl = document.getElementById('profile-flat');
    const wingEl = document.getElementById('profile-wing');
    const userAvatar = document.getElementById('profile-avatar');
    const roleBadge = document.getElementById('profile-role-badge');
    const societyEl = document.getElementById('profile-society');
    const residentsCountEl = document.getElementById('profile-residents-count');
    
    console.log('[COMMITTEE-PROFILE] DOM Elements found:', {
      nameEl: !!nameEl,
      emailEl: !!emailEl,
      phoneEl: !!phoneEl,
      roleEl: !!roleEl,
      flatEl: !!flatEl,
      wingEl: !!wingEl,
      userAvatar: !!userAvatar,
      roleBadge: !!roleBadge,
      societyEl: !!societyEl,
      residentsCountEl: !!residentsCountEl
    });
    
    // Format full name
    const nameValue = user.full_name || [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || user.email || 'User';
    
    // Get avatar initial
    const avatarInitial = (user.full_name || user.first_name || user.last_name || user.username || user.email || 'U')[0].toUpperCase();
    
    // Format role for display
    const roleDisplay = user.role ? user.role.charAt(0).toUpperCase() + user.role.slice(1) : 'User';
    
    // Update DOM elements
    document.getElementById('header-user-name').textContent = nameValue;
    document.getElementById('header-avatar').textContent = avatarInitial;
    document.getElementById('header-role').textContent = roleDisplay;
    document.getElementById('header-society').textContent = user.society_name || 'Committee';
    if (nameEl) nameEl.textContent = nameValue;
    if (emailEl) emailEl.textContent = user.email || 'N/A';
    if (phoneEl) phoneEl.textContent = user.phone || 'N/A';
    if (roleEl) roleEl.textContent = roleDisplay;
    if (flatEl) flatEl.textContent = user.flat_no || 'N/A';
    if (wingEl) wingEl.textContent = user.wing || 'N/A';
    if (userAvatar) userAvatar.textContent = avatarInitial;
    if (roleBadge) roleBadge.textContent = roleDisplay;
    if (societyEl) societyEl.textContent = user.society_name || 'N/A';

    if (residentsCountEl) {
      try {
        const resRes = await api.get('/auth/resident/list/');
        if (resRes.ok) {
          const resResult = await resRes.json();
          if (resResult.success && resResult.data) {
            residentsCountEl.textContent = resResult.data.length;
          } else {
            residentsCountEl.textContent = '0';
          }
        } else {
          residentsCountEl.textContent = '0';
        }
      } catch (err) {
        console.error('Error fetching residents count for profile:', err);
        residentsCountEl.textContent = '0';
      }
    }
    
    console.log('[COMMITTEE-PROFILE] Profile loaded successfully');
  } catch (e) {
    console.error('[COMMITTEE-PROFILE] Error loading profile:', e);
    // Fallback to cached data
    const user = auth.getUser();
    console.log('[COMMITTEE-PROFILE] Fallback user:', user);
    if (user) {
      const nameEl = document.getElementById('profile-name');
      const emailEl = document.getElementById('profile-email');
      const phoneEl = document.getElementById('profile-phone');
      const userAvatar = document.getElementById('profile-avatar');
      const societyEl = document.getElementById('profile-society');
      
      const nameValue = user.full_name || [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || user.email || 'User';
      const avatarInitial = (user.full_name || user.first_name || user.last_name || user.username || user.email || 'U')[0].toUpperCase();
      
      if (nameEl) nameEl.textContent = nameValue;
      if (emailEl) emailEl.textContent = user.email || 'N/A';
      if (phoneEl) phoneEl.textContent = user.phone || 'N/A';
      if (userAvatar) userAvatar.textContent = avatarInitial;
      if (societyEl) societyEl.textContent = user.society_name || 'N/A';
    }
  }
}

async function editProfile() {
  try {
    const cachedUser = auth.getUser() || JSON.parse(localStorage.getItem('panchayat_user') || 'null');
    if (!cachedUser) {
      showToast('Unable to load profile for editing', 'error');
      return;
    }

    const nameInput = document.getElementById('edit-profile-name');
    const emailInput = document.getElementById('edit-profile-email');
    const phoneInput = document.getElementById('edit-profile-phone');

    if (nameInput) nameInput.value = cachedUser.full_name || [cachedUser.first_name, cachedUser.last_name].filter(Boolean).join(' ') || '';
    if (emailInput) emailInput.value = cachedUser.email || '';
    if (phoneInput) phoneInput.value = cachedUser.phone || '';

    const modalElement = document.getElementById('editProfileModal');
    if (!modalElement) {
      showToast('Edit profile modal is unavailable', 'error');
      return;
    }

    const modal = new bootstrap.Modal(modalElement);
    modal.show();
  } catch (e) {
    console.error('PROFILE', 'Error opening edit profile form:', e);
    showToast('Failed to open edit profile form', 'error');
  }
}

async function saveProfile(event) {
  event.preventDefault();

  const email = document.getElementById('edit-profile-email')?.value.trim();
  const phone = document.getElementById('edit-profile-phone')?.value.trim();

  if (!email) {
    showToast('Email is required', 'error');
    return;
  }

  const payload = {
    email,
    phone: phone || null
  };

  const btn = document.querySelector('#edit-profile-form button[type="submit"]');
  setButtonLoading(btn, true);

  try {
    const res = await api.patch('/auth/me/', payload);
    const result = await res.json();

    if (res.ok && result.success) {
      showToast('Profile updated successfully', 'success');
      localStorage.setItem('panchayat_user', JSON.stringify(result.data));
      loadProfile();
      const modalElement = document.getElementById('editProfileModal');
      const modal = bootstrap.Modal.getInstance(modalElement) || new bootstrap.Modal(modalElement);
      modal.hide();
    } else {
      const errorMessage = result.message || result.error || (result.errors ? Object.values(result.errors).flat().join(', ') : 'Failed to update profile');
      showToast(errorMessage, 'error');
    }
  } catch (e) {
    console.error('PROFILE', 'Error saving profile:', e);
    showToast('Error saving profile', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
}

// ============================================
// Change Password Form Handler
// ============================================
document.getElementById('change-password-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  log('PASSWORD', 'Change password form submitted');
  
  const currentPassword = document.getElementById('current-password').value;
  const newPassword = document.getElementById('new-password').value;
  const confirmPassword = document.getElementById('confirm-password').value;
  
  // Client-side validation
  if (!currentPassword) {
    showToast('Please enter your current password', 'error');
    return;
  }
  
  if (!newPassword) {
    showToast('Please enter a new password', 'error');
    return;
  }
  
  if (newPassword.length < 8) {
    showToast('New password must be at least 8 characters long', 'error');
    return;
  }
  
  if (newPassword !== confirmPassword) {
    showToast('New passwords do not match', 'error');
    return;
  }
  
  if (currentPassword === newPassword) {
    showToast('New password must be different from current password', 'error');
    return;
  }
  
  const btn = e.target.querySelector('button[type="submit"]');
  setButtonLoading(btn, true);
  
  try {
    const res = await api.post('/auth/change-password/', {
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword
    });
    
    const result = await res.json();
    log('PASSWORD', 'Change password response:', result);
    
    if (res.ok && result.success) {
      showToast('Password changed successfully! Please log in again.', 'success');
      e.target.reset();
      
      // Close modal
      const modal = document.getElementById('changePasswordModal');
      if (modal) {
        const bsModal = bootstrap.Modal.getInstance(modal);
        if (bsModal) bsModal.hide();
      }
      
      // Log out user after successful password change
      setTimeout(() => {
        auth.logout();
        window.location.href = '/login/';
      }, 2000);
    } else {
      showToast(result.message || result.error || 'Failed to change password', 'error');
    }
  } catch (e) {
    console.error('PASSWORD', 'Error:', e);
    showToast('Failed to change password. Please try again.', 'error');
  }
  
  setButtonLoading(btn, false);
});

// ============================================
// Initialize Profile on Tab Switch
// ============================================
document.addEventListener('DOMContentLoaded', async () => {
  // Load society name
  try {
    const res = await api.get('/auth/me/');
    const result = await res.json();
    if (result.success && result.data && result.data.society_name) {
      const societyEl = document.getElementById('society-name');
      if (societyEl) societyEl.textContent = result.data.society_name;
    }
  } catch (e) {
    console.error('Error loading society:', e);
  }
  
  // Override switchTab to load profile when profile tab is activated
  const originalSwitchTab = window.switchTab;
  window.switchTab = function(tabId) {
    originalSwitchTab(tabId);
    if (tabId === 'profile') {
      loadProfile();
    }
    if (tabId === 'residents') {
      loadResidents();
    }
    if (tabId === 'chat') {
      if (typeof initChat === 'function') {
        initChat();
      }
    }
    if (tabId === 'services') {
      loadServices();
    }
    if (tabId === 'guards') {
      loadGuards();
    }
    if (tabId === 'visitors') {
      loadVisitorLogs();
    }
    if (tabId === 'polls') {
      loadPolls();
    }
    // Stop chat polling when leaving chat tab
    if (tabId !== 'chat' && typeof stopPolling === 'function') {
      stopPolling();
    }
  };

  const activeTabLink = document.querySelector('.sidebar .nav-link.active');
  const activeTab = activeTabLink?.dataset?.tab || (document.getElementById('tab-profile')?.classList.contains('active') ? 'profile' : (document.getElementById('tab-chat')?.classList.contains('active') ? 'chat' : null));
  if (activeTab === 'profile') {
    loadProfile();
  }
  if (activeTab === 'residents') {
    loadResidents();
  }
  if (activeTab === 'chat' && typeof initChat === 'function') {
    initChat();
  }
});

// Toggle notice body expand/collapse
window.toggleNoticeBody = function(noticeId) {
  const bodyEl = document.getElementById(`notice-body-${noticeId}`);
  const iconEl = document.getElementById(`toggle-icon-${noticeId}`);
  
  if (bodyEl && iconEl) {
    bodyEl.classList.toggle('collapsed');
    iconEl.classList.toggle('fa-rotate-90');
  }
};

// Event delegation for complaint note buttons
document.addEventListener('click', function(e) {
  const btn = e.target.closest('[id^="add-note-btn-"]');
  if (btn) {
    const complaintId = parseInt(btn.dataset.id);
    console.log('[NOTES] Button clicked, complaint ID:', complaintId);
    addComplaintNote(complaintId);
  }
});

// ============================================
// Resident Management
// ============================================

async function exportResidentsReport() {
  try {
    const res = await api.get('/auth/resident/list/');
    const result = await res.json();
    
    if (!result.success || !result.data) {
      showToast('Failed to load residents for export', 'error');
      return;
    }
    
    const residents = result.data;
    const societyName = document.getElementById('society-name')?.textContent || 'Society Name';
    
    // Fetch committee members for signatures
    let secretaryName = '_______________________';
    let treasurerName = '_______________________';
    try {
      const usersRes = await api.get('/auth/users/');
      const usersResult = await usersRes.json();
      
      // Handle various response structures (consistent wrapper vs DRF default/paginated)
      const usersList = usersResult.data || usersResult.results || (Array.isArray(usersResult) ? usersResult : []);
      
      const sec = usersList.find(u => String(u.role).toLowerCase() === 'secretary');
      const tre = usersList.find(u => String(u.role).toLowerCase() === 'treasurer');
      
      if (sec) {
        const name = (sec.full_name || '').trim();
        secretaryName = name || (sec.email ? sec.email.split('@')[0] : 'Secretary');
      }
      
      if (tre) {
        const name = (tre.full_name || '').trim();
        treasurerName = name || (tre.email ? tre.email.split('@')[0] : 'Treasurer');
      }
    } catch (e) {
      console.warn('Failed to load committee members for signatures', e);
    }
    
    const printWindow = window.open('', '_blank');
    
    let html = `
    <!DOCTYPE html>
    <html>
    <head>
      <title>Resident List Report</title>
      <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
      <style>
        body { 
          font-family: 'Inter', sans-serif; 
          padding: 40px; 
          color: #1e293b;
          margin: 0;
          background: #fff;
        }
        .report-container {
          max-width: 1000px;
          margin: 0 auto;
        }
        .header { 
          text-align: center; 
          margin-bottom: 40px; 
          border-bottom: 3px solid #3b82f6; 
          padding-bottom: 24px; 
        }
        .society-name { 
          font-size: 32px; 
          font-weight: 700; 
          color: #0f172a; 
          margin: 0 0 8px 0; 
          text-transform: uppercase; 
          letter-spacing: 1.5px; 
        }
        .report-title { 
          font-size: 18px; 
          color: #64748b; 
          font-weight: 500;
          letter-spacing: 0.5px;
        }
        .meta-info {
          display: flex;
          justify-content: space-between;
          margin-bottom: 24px;
          color: #475569;
          font-size: 14px;
        }
        table { 
          width: 100%; 
          border-collapse: collapse; 
          margin-bottom: 60px; 
        }
        th, td { 
          border: 1px solid #e2e8f0; 
          padding: 14px 16px; 
          text-align: left; 
        }
        th { 
          background-color: #f8fafc; 
          color: #334155; 
          font-weight: 600; 
          font-size: 13px; 
          text-transform: uppercase; 
          letter-spacing: 0.5px; 
        }
        td {
          font-size: 14px;
        }
        tr:nth-child(even) { background-color: #f8fafc; }
        .footer { 
          margin-top: 80px; 
          display: flex; 
          justify-content: space-between; 
          padding: 0 40px;
          page-break-inside: avoid; 
        }
        .signature-box { 
          width: 200px; 
          text-align: center; 
        }
        .signature-name {
          font-size: 16px;
          font-weight: 600;
          color: #0f172a;
          margin-bottom: 8px;
          min-height: 24px; /* Ensure space even if empty */
        }
        .signature-line { 
          border-top: 2px solid #334155; 
          padding-top: 12px; 
          font-weight: 600; 
          color: #334155;
          font-size: 15px;
        }
        @media print {
          body { padding: 0; }
          .report-container { max-width: none; }
          @page { margin: 2cm; }
        }
      </style>
    </head>
    <body>
      <div class="report-container">
        <div class="header">
          <h1 class="society-name">${societyName}</h1>
          <div class="report-title">Official Resident Directory</div>
        </div>
        
        <div class="meta-info">
          <div><strong>Total Residents:</strong> ${residents.length}</div>
          <div><strong>Date Generated:</strong> ${new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })}</div>
        </div>
        
        <table>
          <thead>
            <tr>
              <th width="5%">#</th>
              <th width="25%">Name</th>
              <th width="30%">Email</th>
              <th width="12%">Flat No</th>
              <th width="10%">Wing No</th>
              <th width="18%">Mobile No</th>
            </tr>
          </thead>
          <tbody>
    `;
    
    if (residents.length === 0) {
      html += `<tr><td colspan="6" style="text-align:center; padding: 30px;">No residents found.</td></tr>`;
    } else {
      residents.forEach((r, index) => {
        html += `
          <tr>
            <td>${index + 1}</td>
            <td><strong>${r.user_name || '-'}</strong></td>
            <td>${r.user_email || '-'}</td>
            <td>${r.flat_no || '-'}</td>
            <td>${r.wing_no || '-'}</td>
            <td>${r.mobile_no || '-'}</td>
          </tr>
        `;
      });
    }
    
    html += `
          </tbody>
        </table>
        
        <div class="footer">
          <div class="signature-box">
            <div class="signature-name">${secretaryName}</div>
            <div class="signature-line">Secretary</div>
          </div>
          <div class="signature-box">
            <div class="signature-name">${treasurerName}</div>
            <div class="signature-line">Treasurer</div>
          </div>
        </div>
      </div>
      
      <script>
        window.onload = function() {
          setTimeout(() => {
            window.print();
          }, 500);
        };
      </script>
    </body>
    </html>
    `;
    
    printWindow.document.write(html);
    printWindow.document.close();
    
  } catch (e) {
    console.error('Export error:', e);
    showToast('An error occurred during export', 'error');
  }
}

async function loadResidents() {
  try {
    const res = await api.get('/auth/resident/list/');
    const result = await res.json();
    
    const tbody = document.getElementById('residents-tbody');
    const countBadge = document.getElementById('resident-count');
    
    if (result.success && result.data) {
      if (countBadge) countBadge.textContent = result.data.length;
      
      if (result.data.length === 0) {
        tbody.innerHTML = `
          <tr>
            <td colspan="5" class="text-center text-muted py-4">
              <div class="empty-state">
                <i class="fas fa-users empty-state-icon"></i>
                <h4>No Residents</h4>
                <p>Add residents to your society</p>
              </div>
            </td>
          </tr>
        `;
        return;
      }
      
      tbody.innerHTML = result.data.map(r => `
        <tr>
          <td data-label="Name">${r.user_name || 'N/A'}</td>
          <td data-label="Email">${r.user_email || 'N/A'}</td>
          <td data-label="Flat number">${r.flat_no || 'N/A'}</td>
          <td data-label="Wing">${r.wing_no || 'N/A'}</td>
          <td data-label="Mobile">${r.mobile_no || 'N/A'}</td>
        </tr>
      `).join('');
    } else {
      tbody.innerHTML = `
        <tr>
          <td colspan="5" class="text-center text-danger py-4">Failed to load residents</td>
        </tr>
      `;
    }
  } catch (e) {
    console.error('Error loading residents:', e);
    const tbody = document.getElementById('residents-tbody');
    tbody.innerHTML = `
      <tr>
        <td colspan="5" class="text-center text-danger py-4">Failed to load residents</td>
      </tr>
    `;
  }
}

async function addResident() {
  const password = document.getElementById('resident-password').value;
  const confirmPassword = document.getElementById('resident-confirm-password').value;
  
  if (password !== confirmPassword) {
    showToast('Passwords do not match', 'error');
    return;
  }
  
  if (password.length < 6) {
    showToast('Password must be at least 6 characters', 'error');
    return;
  }
  
  const data = {
    name: document.getElementById('resident-name').value,
    email: document.getElementById('resident-email').value,
    mobile_no: document.getElementById('resident-mobile').value,
    flat_no: document.getElementById('resident-flat').value,
    wing_no: document.getElementById('resident-wing').value,
    password: password,
    confirm_password: confirmPassword
  };
  
  const btn = document.querySelector('#resident-form .btn-primary');
  setButtonLoading(btn, true);
  
  try {
    const res = await api.post('/auth/resident/add/', data);
    const result = await res.json();
    
    if (result.success) {
      showToast('Resident added successfully', 'success');
      document.getElementById('resident-form').reset();
      loadResidents();
    } else {
      showToast(result.message || 'Failed to add resident', 'error');
    }
  } catch (e) {
    showToast('Error adding resident', 'error');
  }
  
  setButtonLoading(btn, false);
}

// Security Guards management
async function loadGuards() {
  const tbody = document.getElementById('guards-tbody');
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="6" class="text-center py-4"><div class="spinner"></div></td></tr>';

  try {
    const res = await api.get('/visitors/guards/');
    const result = await res.json();
    if (result.success && result.data) {
      const guards = result.data;
      window.currentGuards = guards;
      if (guards.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted py-4">No security guards registered.</td></tr>';
        return;
      }

      tbody.innerHTML = guards.map(g => `
        <tr>
          <td data-label="Name"><strong>${g.name}</strong></td>
          <td data-label="Email">${g.email}</td>
          <td data-label="Phone">${g.phone || '-'}</td>
          <td data-label="Status"><span class="badge bg-${g.is_active ? 'success' : 'danger'}">${g.is_active ? 'Active' : 'Inactive'}</span></td>
          <td data-label="Joined">${new Date(g.created_at).toLocaleDateString()}</td>
          <td data-label="Actions">
            <button class="btn btn-sm btn-primary me-1" onclick="editGuard(${g.id})">
              <i class="fas fa-edit me-1"></i> Edit
            </button>
            <button class="btn btn-sm btn-danger" onclick="deleteGuard(${g.id})">
              <i class="fas fa-trash-alt me-1"></i> Delete
            </button>
          </td>
        </tr>
      `).join('');
    } else {
      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger py-4">Failed to load guards list.</td></tr>';
    }
  } catch (err) {
    console.error('Error loading guards:', err);
    tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger py-4">Connection error.</td></tr>';
  }
}

async function addGuard() {
  const name = document.getElementById('guard-name').value.trim();
  const email = document.getElementById('guard-email').value.trim();
  const phone = document.getElementById('guard-phone').value.trim();
  const password = document.getElementById('guard-password').value;
  const confirmPassword = document.getElementById('guard-confirm-password').value;

  if (!name || !email || !password || !confirmPassword) {
    showToast('Please fill all required fields', 'warning');
    return;
  }

  if (password !== confirmPassword) {
    showToast('Passwords do not match', 'danger');
    return;
  }

  const submitBtn = document.getElementById('submit-guard-btn');
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span> Adding...';
  }

  try {
    const res = await api.post('/visitors/guards/', {
      name,
      email,
      phone,
      password,
      confirm_password: confirmPassword
    });
    const result = await res.json();
    if (result.success) {
      showToast('Security Guard added successfully!', 'success');
      document.getElementById('guard-form').reset();
      
      // Close the modal
      const modalEl = document.getElementById('guardModal');
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();

      loadGuards();
    } else {
      showToast(result.message || 'Failed to add guard account.', 'danger');
    }
  } catch (err) {
    console.error('Error adding guard:', err);
    showToast('Connection error. Failed to add guard.', 'danger');
  }

  if (submitBtn) {
    submitBtn.disabled = false;
    submitBtn.innerHTML = '<i class="fas fa-save me-2"></i>Save Guard';
  }
}

async function deleteGuard(guardId) {
  if (!confirm('Are you sure you want to delete this security guard account? This cannot be undone.')) {
    return;
  }

  try {
    const res = await api.delete(`/visitors/guards/${guardId}/`);
    const result = await res.json();
    if (result.success) {
      showToast('Security Guard account deleted successfully', 'success');
      loadGuards();
    } else {
      showToast(result.message || 'Failed to delete guard account', 'danger');
    }
  } catch (err) {
    console.error('Error deleting guard:', err);
    showToast('Connection error. Failed to delete guard.', 'danger');
  }
}

// Global modal viewer for photos
function showPhotoModal(photoUrl, name) {
  let modalHtml = `
    <div class="modal fade animate__animated animate__fadeIn" id="visitorPhotoModal" tabindex="-1" aria-hidden="true">
      <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content shadow-lg border-0" style="border-radius: 16px; overflow: hidden;">
          <div class="modal-header bg-success text-white border-0">
            <h5 class="modal-title fw-bold"><i class="fas fa-camera me-2"></i>Photo of ${name}</h5>
            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
          </div>
          <div class="modal-body text-center bg-dark p-2">
            <img src="${photoUrl}" class="img-fluid rounded" alt="Visitor Photo" style="max-height: 80vh; object-fit: contain; width: 100%;">
          </div>
        </div>
      </div>
    </div>
  `;
  const existing = document.getElementById('visitorPhotoModal');
  if (existing) {
    existing.remove();
  }
  document.body.insertAdjacentHTML('beforeend', modalHtml);
  const myModal = new bootstrap.Modal(document.getElementById('visitorPhotoModal'));
  myModal.show();
}
window.showPhotoModal = showPhotoModal;

function showComplaintPhotoModal(photoUrl, title) {
  let modalHtml = `
    <div class="modal fade animate__animated animate__fadeIn" id="complaintPhotoModal" tabindex="-1" aria-hidden="true">
      <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content shadow-lg border-0" style="border-radius: 16px; overflow: hidden;">
          <div class="modal-header bg-primary text-white border-0">
            <h5 class="modal-title fw-bold"><i class="fas fa-camera me-2"></i>Proof: ${title}</h5>
            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
          </div>
          <div class="modal-body text-center bg-dark p-2">
            <img src="${photoUrl}" class="img-fluid rounded" alt="Complaint Proof" style="max-height: 80vh; object-fit: contain; width: 100%;">
          </div>
        </div>
      </div>
    </div>
  `;
  const existing = document.getElementById('complaintPhotoModal');
  if (existing) {
    existing.remove();
  }
  document.body.insertAdjacentHTML('beforeend', modalHtml);
  const myModal = new bootstrap.Modal(document.getElementById('complaintPhotoModal'));
  myModal.show();
}
window.showComplaintPhotoModal = showComplaintPhotoModal;

// Visitor Logs administration
async function loadVisitorLogs() {
  const tbody = document.getElementById('visitors-tbody');
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="8" class="text-center py-4"><div class="spinner"></div></td></tr>';

  const nameVal = document.getElementById('comm-log-filter-name') ? document.getElementById('comm-log-filter-name').value.trim() : '';
  const dateVal = document.getElementById('comm-log-filter-date') ? document.getElementById('comm-log-filter-date').value : '';
  const monthVal = document.getElementById('comm-log-filter-month') ? document.getElementById('comm-log-filter-month').value : '';

  let url = '/visitors/?';
  if (nameVal) url += `name=${encodeURIComponent(nameVal)}&`;
  if (dateVal) url += `date=${encodeURIComponent(dateVal)}&`;
  if (monthVal) url += `month=${encodeURIComponent(monthVal)}&`;

  try {
    const res = await api.get(url);
    const result = await res.json();
    if (result.success && result.data) {
      const visitors = result.data;
      if (visitors.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted py-4">No visitor logs found.</td></tr>';
        return;
      }

      tbody.innerHTML = visitors.map(v => {
        let badgeClass = 'secondary';
        let statusText = v.status;
        if (v.status === 'pending') { badgeClass = 'warning'; statusText = 'Pending Approval'; }
        else if (v.status === 'approved') { badgeClass = 'success'; statusText = 'Approved'; }
        else if (v.status === 'denied') { badgeClass = 'danger'; statusText = 'Denied'; }
        else if (v.status === 'entered') { badgeClass = 'info'; statusText = 'Inside'; }
        else if (v.status === 'exited') { badgeClass = 'secondary'; statusText = 'Exited'; }

        const entryTime = v.entry_time ? new Date(v.entry_time).toLocaleString() : '-';
        const exitTime = v.exit_time ? new Date(v.exit_time).toLocaleString() : '-';

        const photoHtml = v.photo ?
          `<img src="${v.photo}" class="visitor-photo-thumbnail" onclick="showPhotoModal('${v.photo}', '${v.name.replace(/'/g, "\\'")}')" title="View Visitor Photo" style="width: 32px; height: 32px;">` :
          `<div class="visitor-photo-placeholder" style="width: 32px; height: 32px; font-size: 0.7rem;"><i class="fas fa-user text-muted"></i></div>`;

        return `
          <tr>
            <td data-label="Visitor">
              <div class="d-flex align-items-center gap-2">
                ${photoHtml}
                <strong>${v.name}</strong>
              </div>
            </td>
            <td data-label="Phone">${v.phone}</td>
            <td data-label="Flat / Wing">Flat ${v.wing}-${v.flat_no}</td>
            <td data-label="Purpose">${v.purpose}</td>
            <td data-label="Host">${v.resident_name}</td>
            <td data-label="Status"><span class="badge bg-${badgeClass}">${statusText}</span></td>
            <td data-label="Check-in / out">
              <div class="small">In: ${entryTime}</div>
              <div class="small text-muted">Out: ${exitTime}</div>
            </td>
            <td data-label="Actions">
              <button class="btn btn-sm btn-outline-danger border-0" onclick="deleteVisitorLog(${v.id})" title="Delete Visitor Log">
                <i class="fas fa-trash-alt"></i>
              </button>
            </td>
          </tr>
        `;
      }).join('');
    } else {
      tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">Failed to load visitor logs.</td></tr>';
    }
  } catch (err) {
    console.error('Error loading visitor logs:', err);
    tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">Connection error.</td></tr>';
  }
}

async function deleteVisitorLog(id) {
  if (!confirm("Are you sure you want to delete this visitor log?")) {
    return;
  }
  try {
    const response = await api.delete(`/visitors/${id}/`);
    const result = await response.json();
    if (result.success) {
      showToast(result.message || 'Visitor log deleted successfully', 'success');
      loadVisitorLogs();
    } else {
      showToast(result.message || 'Failed to delete visitor log', 'danger');
    }
  } catch(err) {
    console.error(err);
    showToast('Connection error. Failed to delete visitor log.', 'danger');
  }
}

function resetCommLogsFilter() {
  if (document.getElementById('comm-log-filter-name')) document.getElementById('comm-log-filter-name').value = '';
  if (document.getElementById('comm-log-filter-date')) document.getElementById('comm-log-filter-date').value = '';
  if (document.getElementById('comm-log-filter-month')) document.getElementById('comm-log-filter-month').value = '';
  loadVisitorLogs();
}

async function deleteCommOldLogs() {
  if (!confirm("Are you sure you want to permanently delete all visitor logs older than a month?")) {
    return;
  }
  try {
    const response = await api.delete('/visitors/delete-old/');
    const result = await response.json();
    if (result.success) {
      showToast(result.message, 'success');
      loadVisitorLogs();
    } else {
      showToast(result.message || 'Failed to delete old logs', 'danger');
    }
  } catch(err) {
    console.error(err);
    showToast('Connection error. Failed to delete old logs.', 'danger');
  }
}

async function exportCommLogs() {
  let exportDate = document.getElementById('comm-log-filter-date') ? document.getElementById('comm-log-filter-date').value : '';
  if (!exportDate) {
    exportDate = prompt("Please enter the specific date to export (YYYY-MM-DD):", new Date().toISOString().split('T')[0]);
    if (!exportDate) return;
  }
  
  try {
    const response = await api.get(`/visitors/export/?date=${exportDate}`);
    if (response.status === 200) {
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `visitor_logs_${exportDate}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      showToast('Export successful!', 'success');
    } else {
      const result = await response.json();
      showToast(result.message || 'Export failed.', 'danger');
    }
  } catch (err) {
    console.error('Export error:', err);
    showToast('Failed to download export file.', 'danger');
  }
}

function editGuard(guardId) {
  const guard = (window.currentGuards || []).find(g => g.id === guardId);
  if (!guard) return;
  
  document.getElementById('edit-guard-id').value = guard.id;
  document.getElementById('edit-guard-name').value = guard.name;
  document.getElementById('edit-guard-email').value = guard.email;
  document.getElementById('edit-guard-phone').value = guard.phone || '';
  document.getElementById('edit-guard-password').value = '';
  document.getElementById('edit-guard-confirm-password').value = '';
  
  const modalEl = document.getElementById('editGuardModal');
  const modal = new bootstrap.Modal(modalEl);
  modal.show();
}

async function updateGuard() {
  const id = document.getElementById('edit-guard-id').value;
  const name = document.getElementById('edit-guard-name').value.trim();
  const email = document.getElementById('edit-guard-email').value.trim();
  const phone = document.getElementById('edit-guard-phone').value.trim();
  const password = document.getElementById('edit-guard-password').value;
  const confirmPassword = document.getElementById('edit-guard-confirm-password').value;

  if (!name || !email) {
    showToast('Name and Email are required', 'warning');
    return;
  }

  if (password || confirmPassword) {
    if (password !== confirmPassword) {
      showToast('Passwords do not match', 'danger');
      return;
    }
  }

  const updateBtn = document.getElementById('update-guard-btn');
  if (updateBtn) {
    updateBtn.disabled = true;
    updateBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span> Updating...';
  }

  const payload = { name, email, phone };
  if (password) {
    payload.password = password;
    payload.confirm_password = confirmPassword;
  }

  try {
    const res = await api.put(`/visitors/guards/${id}/`, payload);
    const result = await res.json();
    if (result.success) {
      showToast('Security Guard updated successfully!', 'success');
      
      const modalEl = document.getElementById('editGuardModal');
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();
      
      loadGuards();
    } else {
      showToast(result.message || 'Failed to update guard.', 'danger');
    }
  } catch (err) {
    console.error('Error updating guard:', err);
    showToast('Connection error. Failed to update guard.', 'danger');
  }

  if (updateBtn) {
    updateBtn.disabled = false;
    updateBtn.innerHTML = '<i class="fas fa-save me-2"></i>Update Guard';
  }
}

// Make them globally available
window.deleteGuard = deleteGuard;
window.addGuard = addGuard;
window.editGuard = editGuard;
window.updateGuard = updateGuard;
window.loadVisitorLogs = loadVisitorLogs;
window.deleteVisitorLog = deleteVisitorLog;
window.loadGuards = loadGuards;
window.resetCommLogsFilter = resetCommLogsFilter;
window.deleteCommOldLogs = deleteCommOldLogs;
window.exportCommLogs = exportCommLogs;

// ==========================================
// EMERGENCY ALERT SYSTEM ACTIONS & LISTENERS
// ==========================================

let emergencySocket = null;
let activeEmergencies = [];
let currentSirenType = null;
let currentSirenInterval = null;
let currentSirenAudioCtx = null;
let currentSirenOsc = null;

let invalidateAlertSnapshot = () => {};
function connectEmergencyWebSocket() {
  const token = localStorage.getItem('panchayat_token');
  if (!token) return;

  const loc = window.location;
  const wsStart = loc.protocol === 'https:' ? 'wss://' : 'ws://';
  const wsUrl = `${wsStart}${loc.host}/ws/alerts/?token=${token}`;

  console.log('[COMMITTEE-WS] Connecting to:', wsUrl);
  emergencySocket = new WebSocket(wsUrl);

  emergencySocket.onmessage = function(e) {
    try {
      const data = JSON.parse(e.data);
      console.log('[COMMITTEE-WS] Received event:', data);

      invalidateAlertSnapshot();
      if (data.type === 'initial_alerts') {
        activeEmergencies = data.alerts;
        sortActiveEmergencies();
        renderActiveEmergencies();
        updateFireModalState();
        updateSirenState();
        updateEmergencyPanelVisibility();
      } else if (data.action === 'triggered') {
        if (!activeEmergencies.some(a => a.id === data.alert.id)) handleNewEmergencyAlert(data.alert);
      } else if (data.action === 'cancelled' || data.action === 'resolved') {
        activeEmergencies = activeEmergencies.filter(a => a.id !== data.alert.id);
        sortActiveEmergencies();
        renderActiveEmergencies();
        updateFireModalState();
        updateSirenState();
        updateEmergencyPanelVisibility();
        showEmergencyToast(data.alert, data.action);
      }
    } catch(err) {
      console.error('[COMMITTEE-WS] Message parsing error:', err);
    }
  };

  emergencySocket.onclose = function(e) {
    console.log('[COMMITTEE-WS] Connection closed. Reconnecting in 5s...', e);
    setTimeout(connectEmergencyWebSocket, 5000);
  };

  emergencySocket.onerror = function(err) {
    console.error('[COMMITTEE-WS] WebSocket error:', err);
  };
}

function handleNewEmergencyAlert(alert) {
  if (!activeEmergencies.some(a => a.id === alert.id)) {
    activeEmergencies.push(alert);
  }
  sortActiveEmergencies();
  renderActiveEmergencies();
  updateFireModalState();
  updateSirenState();
  updateEmergencyPanelVisibility();
  showEmergencyToast(alert, 'triggered');
}

function showEmergencyToast(alert, action) {
  let message = "";
  let style = "info";
  if (action === 'triggered') {
    message = `🚨 ACTIVE EMERGENCY: ${alert.alert_type_display.toUpperCase()} at ${alert.location} triggered by ${alert.user_name}!`;
    style = "danger";
  } else {
    message = `Emergency alert at ${alert.location} has been marked ${action}.`;
    style = "success";
  }
  showToast(message, style);
}

function sortActiveEmergencies() {
  activeEmergencies.sort((a, b) => {
    if (a.priority !== b.priority) {
      return a.priority - b.priority;
    }
    return new Date(b.created_at) - new Date(a.created_at);
  });
}

function renderActiveEmergencies() {
  const listEl = document.getElementById('committee-active-alerts-list');
  if (!listEl) return;

  if (activeEmergencies.length === 0) {
    listEl.innerHTML = `
      <div class="text-center py-4 text-muted">
        <i class="fas fa-shield-alt fs-3 mb-2 text-secondary"></i>
        <p class="mb-0">No active emergencies in the society.</p>
      </div>
    `;
    return;
  }

  let html = '';
  activeEmergencies.forEach(a => {
    let cardClass = '';
    let icon = '';
    if (a.alert_type === 'fire') {
      cardClass = 'alert-card-fire';
      icon = '🔥';
    } else if (a.alert_type === 'medical') {
      cardClass = 'alert-card-medical';
      icon = '🚑';
    } else if (a.alert_type === 'theft') {
      cardClass = 'alert-card-theft';
      icon = '🚨';
    }

    const createdTime = new Date(a.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

    html += `
      <div class="card ${cardClass} p-3 mb-2 shadow-sm rounded-3">
        <div class="d-flex justify-content-between align-items-start">
          <div>
            <h5 class="fw-bold mb-1">${icon} ${a.alert_type_display.toUpperCase()} EMERGENCY</h5>
            <p class="mb-1 fw-semibold"><i class="fas fa-map-marker-alt me-1"></i> Location: ${a.location}</p>
            <p class="mb-0 small opacity-90">Triggered by: ${a.user_name} (${a.user_role}) at ${createdTime}</p>
          </div>
          <div>
            <button class="btn btn-light text-danger fw-bold btn-sm shadow-sm" onclick="resolveEmergencyAlert(${a.id})">
              <i class="fas fa-check-circle me-1"></i>Resolve Alert
            </button>
          </div>
        </div>
      </div>
    `;
  });

  listEl.innerHTML = html;
}

async function resolveEmergencyAlert(alertId) {
  if (!confirm("Are you sure this emergency alert has been addressed and you want to resolve it?")) {
    return;
  }

  try {
    const response = await api.post(`/alerts/${alertId}/resolve/`, {});
    const result = await response.json();
    if (result.success) {
      invalidateAlertSnapshot();
      alertFeedback(result, 'Emergency alert resolved.');
      activeEmergencies = activeEmergencies.filter(a => a.id !== alertId);
      sortActiveEmergencies();
      renderActiveEmergencies();
      updateFireModalState();
      updateSirenState();
      updateEmergencyPanelVisibility();
    } else {
      showToast(result.message || 'Failed to resolve emergency.', 'danger');
    }
  } catch (err) {
    console.error('Resolve emergency error:', err);
    showToast('Network error resolving emergency.', 'danger');
  }
}

function updateFireModalState() {
  const activeFireAlert = activeEmergencies.find(a => a.alert_type === 'fire');
  const fireModalEl = document.getElementById('fireAlertModal');
  if (!fireModalEl) return;
  
  const modalInstance = bootstrap.Modal.getInstance(fireModalEl) || new bootstrap.Modal(fireModalEl);
  
  if (activeFireAlert) {
    document.getElementById('fire-modal-location').textContent = activeFireAlert.location;
    document.getElementById('fire-modal-user').textContent = `${activeFireAlert.user_name} (${activeFireAlert.user_role})`;
    
    const resolveBtn = document.getElementById('btn-resolve-fire-modal');
    if (resolveBtn) {
      resolveBtn.onclick = function() {
        resolveFireFromModal(activeFireAlert.id);
      };
    }
    
    if (!fireModalEl.classList.contains('show')) {
      modalInstance.show();
    }
  } else {
    if (fireModalEl.classList.contains('show')) {
      modalInstance.hide();
    }
  }
}

async function resolveFireFromModal(alertId) {
  try {
    const response = await api.post(`/alerts/${alertId}/resolve/`, {});
    const result = await response.json();
    if (result.success) {
      invalidateAlertSnapshot();
      alertFeedback(result, 'Fire emergency resolved.');
      activeEmergencies = activeEmergencies.filter(a => a.id !== alertId);
      sortActiveEmergencies();
      renderActiveEmergencies();
      updateFireModalState();
      updateSirenState();
      updateEmergencyPanelVisibility();
    } else {
      showToast(result.message || 'Failed to resolve fire emergency.', 'danger');
    }
  } catch (err) {
    console.error('Resolve fire error:', err);
    showToast('Network error resolving fire emergency.', 'danger');
  }
}

function updateEmergencyPanelVisibility() {
  const panel = document.getElementById('committee-emergency-panel');
  const glow = document.getElementById('emergency-viewport-glow');
  if (activeEmergencies.length > 0) {
    if (panel) panel.classList.remove('d-none');
    if (glow) glow.classList.remove('d-none');
  } else {
    if (panel) panel.classList.add('d-none');
    if (glow) glow.classList.add('d-none');
  }
}

function startSiren(type) {
  if (currentSirenInterval) {
    clearInterval(currentSirenInterval);
    currentSirenInterval = null;
  }
  if (currentSirenOsc) {
    try { currentSirenOsc.stop(); } catch(e){}
    currentSirenOsc = null;
  }
  if (!currentSirenAudioCtx) {
    currentSirenAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
  
  const osc = currentSirenAudioCtx.createOscillator();
  const gain = currentSirenAudioCtx.createGain();
  
  osc.connect(gain);
  gain.connect(currentSirenAudioCtx.destination);
  
  gain.gain.setValueAtTime(0.2, currentSirenAudioCtx.currentTime);
  
  let frequency = 440;
  let direction = 1;
  
  if (type === 'fire') {
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(600, currentSirenAudioCtx.currentTime);
    currentSirenInterval = setInterval(() => {
      if (direction === 1) {
        frequency += 50;
        if (frequency >= 1000) direction = -1;
      } else {
        frequency -= 50;
        if (frequency <= 600) direction = 1;
      }
      if (currentSirenAudioCtx && currentSirenAudioCtx.state !== 'suspended') {
        osc.frequency.setValueAtTime(frequency, currentSirenAudioCtx.currentTime);
      }
    }, 30);
  } else if (type === 'medical') {
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(440, currentSirenAudioCtx.currentTime);
    let isHigh = false;
    currentSirenInterval = setInterval(() => {
      isHigh = !isHigh;
      const targetFreq = isHigh ? 660 : 440;
      if (currentSirenAudioCtx && currentSirenAudioCtx.state !== 'suspended') {
        osc.frequency.setValueAtTime(targetFreq, currentSirenAudioCtx.currentTime);
      }
    }, 500);
  } else {
    osc.type = 'sine';
    osc.frequency.setValueAtTime(300, currentSirenAudioCtx.currentTime);
    currentSirenInterval = setInterval(() => {
      if (direction === 1) {
        frequency += 20;
        if (frequency >= 800) direction = -1;
      } else {
        frequency -= 20;
        if (frequency <= 300) direction = 1;
      }
      if (currentSirenAudioCtx && currentSirenAudioCtx.state !== 'suspended') {
        osc.frequency.setValueAtTime(frequency, currentSirenAudioCtx.currentTime);
      }
    }, 40);
  }
  
  osc.start();
  currentSirenOsc = osc;
  currentSirenType = type;
}

function stopSiren() {
  if (currentSirenInterval) {
    clearInterval(currentSirenInterval);
    currentSirenInterval = null;
  }
  if (currentSirenOsc) {
    try { currentSirenOsc.stop(); } catch(e){}
    currentSirenOsc = null;
  }
  currentSirenType = null;
}

function updateSirenState() {
  if (activeEmergencies.length > 0) {
    const highestPriorityAlert = activeEmergencies[0];
    if (currentSirenType !== highestPriorityAlert.alert_type) {
      startSiren(highestPriorityAlert.alert_type);
    }
  } else {
    stopSiren();
  }
}

// Resume audio context on click
document.addEventListener('click', () => {
  if (currentSirenAudioCtx && currentSirenAudioCtx.state === 'suspended') {
    currentSirenAudioCtx.resume();
  }
});

// ============================================
// Polls & Voting System (Committee Logic)
// ============================================
let currentPollsFilter = 'active';

function switchPollsFilter(filter) {
  currentPollsFilter = filter;
  const activeBtn = document.getElementById('btn-polls-active');
  const expiredBtn = document.getElementById('btn-polls-expired');
  if (filter === 'active') {
    if (activeBtn) activeBtn.className = 'btn btn-sm btn-primary px-3 rounded-pill';
    if (expiredBtn) expiredBtn.className = 'btn btn-sm btn-outline-secondary px-3 rounded-pill';
  } else {
    if (activeBtn) activeBtn.className = 'btn btn-sm btn-outline-secondary px-3 rounded-pill';
    if (expiredBtn) expiredBtn.className = 'btn btn-sm btn-primary px-3 rounded-pill';
  }
  loadPolls();
}

async function loadPolls() {
  const container = document.getElementById('polls-list-container');
  if (!container) return;
  container.innerHTML = '<div class="col-12 text-center py-5"><div class="spinner spinner-lg"></div><p class="mt-3 text-muted">Loading polls...</p></div>';

  try {
    const res = await api.get(`/polls/?status=${currentPollsFilter}`);
    const data = await res.json();
    const polls = data.results || data || [];

    if (polls.length === 0) {
      container.innerHTML = `
        <div class="col-12 text-center py-5">
          <div class="empty-state">
            <i class="fas fa-vote-yea empty-state-icon text-muted" style="font-size: 3rem; margin-bottom: 12px; display: block;"></i>
            <h5 class="mt-3 text-muted">No ${currentPollsFilter} polls found</h5>
          </div>
        </div>
      `;
      return;
    }

    container.innerHTML = polls.map(poll => {
      const isExpired = poll.is_expired;
      const totalVotes = poll.total_votes || 0;
      
      // Calculate option progress bars HTML
      const optionsHtml = (poll.options || []).map(opt => {
        const pct = opt.percentage || 0;
        return `
          <div class="mb-3">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="fw-semibold text-secondary small">${opt.text}</span>
              <span class="badge bg-light text-dark small border">${opt.vote_count} votes (${pct}%)</span>
            </div>
            <div class="progress" style="height: 10px; border-radius: 5px; background-color: #f1f5f9;">
              <div class="progress-bar bg-primary" role="progressbar" style="width: ${pct}%; border-radius: 5px;" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"></div>
            </div>
          </div>
        `;
      }).join('');

      // Show list of voters if poll is not anonymous
      let votersHtml = '';
      if (!poll.is_anonymous) {
        votersHtml = `
          <div class="mt-3 pt-3 border-top text-start">
            <button class="btn btn-sm btn-outline-info rounded-pill py-1 px-3" type="button" data-bs-toggle="collapse" data-bs-target="#voters-collapse-${poll.id}" aria-expanded="false">
              <i class="fas fa-users me-1"></i>View Voter Breakdown
            </button>
            <div class="collapse mt-2" id="voters-collapse-${poll.id}">
              <div class="card card-body p-2 bg-light border-0 small text-start" style="border-radius: 8px;">
                <div id="voters-list-${poll.id}"><span class="text-muted">Loading breakdown...</span></div>
              </div>
            </div>
          </div>
        `;
      } else {
        votersHtml = `
          <div class="mt-3 pt-3 border-top small text-muted text-start">
            <i class="fas fa-user-secret me-1"></i>Anonymous poll - Voter identities are hidden.
          </div>
        `;
      }

      return `
        <div class="col-md-6">
          <div class="card border-0 shadow-sm h-100 rounded" style="border-radius: 12px; overflow: hidden; display: flex; flex-direction: column;">
            <div class="card-header bg-white border-0 pt-3 pb-0 d-flex justify-content-between align-items-start">
              <div>
                <span class="badge ${isExpired ? 'bg-danger' : 'bg-success'} rounded-pill">
                  ${isExpired ? 'Expired' : 'Active'}
                </span>
                ${poll.is_anonymous ? '<span class="badge bg-secondary rounded-pill ms-1"><i class="fas fa-user-secret me-1"></i>Anonymous</span>' : ''}
              </div>
              <div class="d-flex gap-1">
                ${!isExpired ? `
                <button class="btn btn-sm btn-outline-primary border-0 rounded-circle" onclick="openEditPollModal(${poll.id})" title="Edit Poll">
                  <i class="fas fa-edit"></i>
                </button>
                ` : ''}
                <button class="btn btn-sm btn-outline-danger border-0 rounded-circle" onclick="deletePoll(${poll.id})" title="Delete Poll">
                  <i class="fas fa-trash"></i>
                </button>
              </div>
            </div>
            <div class="card-body pt-2 d-flex flex-column justify-content-between flex-grow-1">
              <div>
                <h5 class="card-title fw-bold text-dark mb-1 text-start">${poll.title}</h5>
                <p class="card-text text-muted small mb-3 text-start">${poll.description || 'No description provided.'}</p>
                
                <div class="bg-light p-2 rounded mb-3 text-start small" style="border-radius: 8px;">
                  <div><strong>Start:</strong> ${formatDate(poll.start_time)} ${formatTime(poll.start_time)}</div>
                  <div><strong>End:</strong> ${formatDate(poll.end_time)} ${formatTime(poll.end_time)}</div>
                </div>

                <div class="my-3">
                  <div class="d-flex justify-content-between align-items-center mb-2">
                    <span class="fw-bold text-dark small"><i class="fas fa-chart-pie me-1 text-primary"></i>Results</span>
                    <span class="text-muted small">Total: <strong>${totalVotes} votes</strong></span>
                  </div>
                  ${optionsHtml}
                </div>
              </div>
              
              <div>
                ${votersHtml}
                <div class="mt-3 text-end text-muted small">
                  Created by: <strong>${poll.created_by_name || 'Committee'}</strong>
                </div>
              </div>
            </div>
          </div>
        </div>
      `;
    }).join('');

    // Attach listeners for collapsible voter breakdowns (non-anonymous)
    polls.forEach(poll => {
      if (!poll.is_anonymous) {
        const collapseEl = document.getElementById(`voters-collapse-${poll.id}`);
        if (collapseEl) {
          collapseEl.addEventListener('show.bs.collapse', async () => {
            const listDiv = document.getElementById(`voters-list-${poll.id}`);
            if (!listDiv) return;
            try {
              const detailRes = await api.get(`/polls/${poll.id}/`);
              const detail = await detailRes.json();
              const voters = detail.voters || [];
              if (voters.length === 0) {
                listDiv.innerHTML = '<span class="text-muted">No votes registered yet.</span>';
              } else {
                listDiv.innerHTML = voters.map(v => `
                  <div class="d-flex justify-content-between border-bottom py-1">
                    <span><strong>${v.full_name || 'Resident'}</strong></span>
                    <span class="text-primary">${v.option_text}</span>
                  </div>
                `).join('');
              }
            } catch (err) {
              listDiv.innerHTML = '<span class="text-danger">Error loading breakdown.</span>';
            }
          });
        }
      }
    });

  } catch (err) {
    console.error('Error loading polls:', err);
    container.innerHTML = '<div class="col-12 text-center py-5 text-danger"><i class="fas fa-exclamation-triangle me-2"></i>Failed to load polls.</div>';
  }
}

function resetPollForm() {
  const form = document.getElementById('create-poll-form');
  if (form) form.reset();
  
  const startInput = document.getElementById('poll-start-time');
  const endInput = document.getElementById('poll-end-time');
  
  const now = new Date();
  // Adjust time to local string input format: YYYY-MM-DDThh:mm
  const tzOffset = now.getTimezoneOffset() * 60000;
  const localISOTime = (new Date(now.getTime() - tzOffset)).toISOString().slice(0, 16);
  if (startInput) startInput.value = localISOTime;

  const twoDaysLater = new Date(now.getTime() + 2 * 24 * 60 * 60 * 1000);
  const endLocalISOTime = (new Date(twoDaysLater.getTime() - tzOffset)).toISOString().slice(0, 16);
  if (endInput) endInput.value = endLocalISOTime;

  const container = document.getElementById('poll-options-container');
  if (container) {
    container.innerHTML = `
      <div class="input-group poll-option-input-group">
        <span class="input-group-text bg-light fw-bold text-muted">1</span>
        <input type="text" class="form-control poll-option-input" required placeholder="Option 1">
        <button type="button" class="btn btn-outline-danger" disabled onclick="removePollOptionField(this)"><i class="fas fa-trash"></i></button>
      </div>
      <div class="input-group poll-option-input-group mt-2">
        <span class="input-group-text bg-light fw-bold text-muted">2</span>
        <input type="text" class="form-control poll-option-input" required placeholder="Option 2">
        <button type="button" class="btn btn-outline-danger" disabled onclick="removePollOptionField(this)"><i class="fas fa-trash"></i></button>
      </div>
    `;
  }
}

function addPollOptionField() {
  const container = document.getElementById('poll-options-container');
  if (!container) return;

  const groups = container.querySelectorAll('.poll-option-input-group');
  const index = groups.length + 1;

  const newGroup = document.createElement('div');
  newGroup.className = 'input-group poll-option-input-group mt-2 animate__animated animate__fadeIn';
  newGroup.innerHTML = `
    <span class="input-group-text bg-light fw-bold text-muted">${index}</span>
    <input type="text" class="form-control poll-option-input" required placeholder="Option ${index}">
    <button type="button" class="btn btn-outline-danger" onclick="removePollOptionField(this)"><i class="fas fa-trash"></i></button>
  `;
  container.appendChild(newGroup);

  // Enable all delete buttons
  container.querySelectorAll('.poll-option-input-group button').forEach(btn => btn.disabled = false);
}

function removePollOptionField(btn) {
  const container = document.getElementById('poll-options-container');
  if (!container) return;

  const row = btn.closest('.poll-option-input-group');
  row.remove();

  const groups = container.querySelectorAll('.poll-option-input-group');
  groups.forEach((group, idx) => {
    group.querySelector('.input-group-text').textContent = idx + 1;
    const input = group.querySelector('.poll-option-input');
    input.placeholder = `Option ${idx + 1}`;
    
    const deleteBtn = group.querySelector('button');
    if (groups.length <= 2) {
      deleteBtn.disabled = true;
    } else {
      deleteBtn.disabled = false;
    }
  });
}

function parseLocalDateTime(str) {
  if (!str) return null;
  const parts = str.split('T');
  if (parts.length !== 2) return new Date(str);
  const dateParts = parts[0].split('-');
  const timeParts = parts[1].split(':');
  if (dateParts.length !== 3 || timeParts.length < 2) return new Date(str);
  
  const year = parseInt(dateParts[0], 10);
  const month = parseInt(dateParts[1], 10) - 1; // 0-indexed
  const day = parseInt(dateParts[2], 10);
  const hour = parseInt(timeParts[0], 10);
  const minute = parseInt(timeParts[1], 10);
  
  return new Date(year, month, day, hour, minute);
}

async function submitCreatePoll() {
  const title = document.getElementById('poll-title').value.trim();
  const desc = document.getElementById('poll-description').value.trim();
  const start = document.getElementById('poll-start-time').value;
  const end = document.getElementById('poll-end-time').value;
  const isAnon = document.getElementById('poll-is-anonymous').checked;
  const showRes = document.getElementById('poll-show-results').checked;

  if (!title) {
    showToast('Please enter a poll title.', 'error');
    return;
  }
  if (!start || !end) {
    showToast('Please enter start and end times.', 'error');
    return;
  }

  const startDate = parseLocalDateTime(start);
  const endDate = parseLocalDateTime(end);

  if (!startDate || isNaN(startDate.getTime()) || !endDate || isNaN(endDate.getTime())) {
    showToast('Please enter valid start and end dates.', 'error');
    return;
  }

  if (startDate >= endDate) {
    showToast('End time must be after start time.', 'error');
    return;
  }

  const optionInputs = document.querySelectorAll('.poll-option-input');
  const options = [];
  optionInputs.forEach(input => {
    const val = input.value.trim();
    if (val) options.push(val);
  });

  if (options.length < 2) {
    showToast('Please enter at least 2 voting options.', 'error');
    return;
  }

  const data = {
    title: title,
    description: desc,
    start_time: startDate.toISOString(),
    end_time: endDate.toISOString(),
    allow_multiple: false,
    is_anonymous: isAnon,
    show_results: showRes,
    options: options
  };

  const btn = document.querySelector('#createPollModal .modal-footer .btn-primary');
  setButtonLoading(btn, true);

  try {
    const res = await api.post('/polls/', data);
    const result = await res.json();
    if (res.status === 201 && result.success) {
      showToast('Poll launched successfully!', 'success');
      const modalInstance = bootstrap.Modal.getInstance(document.getElementById('createPollModal'));
      if (modalInstance) modalInstance.hide();
      loadPolls();
    } else {
      let errMsg = 'Failed to create poll.';
      if (result.message) {
        errMsg = result.message;
      } else if (result && typeof result === 'object') {
        const errors = [];
        for (const [key, value] of Object.entries(result)) {
          const fieldName = key.replace('_', ' ');
          if (Array.isArray(value)) {
            errors.push(`${fieldName}: ${value.join(', ')}`);
          } else if (typeof value === 'string') {
            errors.push(`${fieldName}: ${value}`);
          }
        }
        if (errors.length > 0) {
          errMsg = errors.join('; ');
        }
      }
      showToast(errMsg, 'error');
    }
  } catch (err) {
    console.error('Create poll error:', err);
    showToast('An error occurred while launching poll.', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
}

async function deletePoll(id) {
  if (!confirm('Are you sure you want to delete this poll? All related votes will be lost.')) return;
  
  try {
    const res = await api.delete(`/polls/${id}/`);
    const result = await res.json();
    if (result.success) {
      showToast('Poll deleted successfully.', 'success');
      loadPolls();
    } else {
      showToast(result.message || 'Failed to delete poll.', 'error');
    }
  } catch (err) {
    showToast('Error deleting poll.', 'error');
  }
}

async function openEditPollModal(id) {
  const form = document.getElementById('edit-poll-form');
  if (form) form.reset();
  
  try {
    const res = await api.get(`/polls/${id}/`);
    const poll = await res.json();
    
    if (poll.is_expired) {
      showToast('Expired polls cannot be edited.', 'error');
      return;
    }
    
    document.getElementById('edit-poll-id').value = poll.id;
    document.getElementById('edit-poll-title').value = poll.title;
    document.getElementById('edit-poll-description').value = poll.description || '';
    
    // Dates formatting to local string for input datetime-local
    if (poll.start_time) {
      const startDate = new Date(poll.start_time);
      const tzOffset = startDate.getTimezoneOffset() * 60000;
      const localStartTime = (new Date(startDate.getTime() - tzOffset)).toISOString().slice(0, 16);
      document.getElementById('edit-poll-start-time').value = localStartTime;
    }
    if (poll.end_time) {
      const endDate = new Date(poll.end_time);
      const tzOffset = endDate.getTimezoneOffset() * 60000;
      const localEndTime = (new Date(endDate.getTime() - tzOffset)).toISOString().slice(0, 16);
      document.getElementById('edit-poll-end-time').value = localEndTime;
    }
    
    document.getElementById('edit-poll-is-anonymous').checked = poll.is_anonymous;
    document.getElementById('edit-poll-show-results').checked = poll.show_results;
    document.getElementById('edit-poll-is-active').checked = poll.is_active;

    const totalVotes = poll.total_votes || 0;
    const warningEl = document.getElementById('edit-poll-options-warning');
    const addOptionBtn = document.getElementById('edit-add-option-btn');
    const container = document.getElementById('edit-poll-options-container');
    
    if (container) {
      container.innerHTML = '';
      
      const options = poll.options || [];
      options.forEach((opt, idx) => {
        const group = document.createElement('div');
        group.className = 'input-group edit-poll-option-input-group mt-2';
        group.innerHTML = `
          <span class="input-group-text bg-light fw-bold text-muted">${idx + 1}</span>
          <input type="text" class="form-control edit-poll-option-input" required placeholder="Option ${idx + 1}" value="${opt.text}">
          <button type="button" class="btn btn-outline-danger edit-option-delete-btn" onclick="removeEditPollOptionField(this)"><i class="fas fa-trash"></i></button>
        `;
        container.appendChild(group);
      });
    }

    if (totalVotes > 0) {
      if (warningEl) warningEl.classList.remove('d-none');
      if (addOptionBtn) addOptionBtn.classList.add('d-none');
      // Disable inputs and buttons
      document.querySelectorAll('.edit-poll-option-input').forEach(input => input.disabled = true);
      document.querySelectorAll('.edit-option-delete-btn').forEach(btn => btn.disabled = true);
    } else {
      if (warningEl) warningEl.classList.add('d-none');
      if (addOptionBtn) addOptionBtn.classList.remove('d-none');
      // Enable inputs and buttons
      document.querySelectorAll('.edit-poll-option-input').forEach(input => input.disabled = false);
      const deleteBtns = document.querySelectorAll('.edit-option-delete-btn');
      deleteBtns.forEach(btn => {
        btn.disabled = deleteBtns.length <= 2;
      });
    }

    const editModal = new bootstrap.Modal(document.getElementById('editPollModal'));
    editModal.show();
  } catch (err) {
    console.error('Error opening edit poll modal:', err);
    showToast('Failed to load poll details.', 'error');
  }
}

function addEditPollOptionField() {
  const container = document.getElementById('edit-poll-options-container');
  if (!container) return;

  const groups = container.querySelectorAll('.edit-poll-option-input-group');
  const index = groups.length + 1;

  const newGroup = document.createElement('div');
  newGroup.className = 'input-group edit-poll-option-input-group mt-2 animate__animated animate__fadeIn';
  newGroup.innerHTML = `
    <span class="input-group-text bg-light fw-bold text-muted">${index}</span>
    <input type="text" class="form-control edit-poll-option-input" required placeholder="Option ${index}">
    <button type="button" class="btn btn-outline-danger edit-option-delete-btn" onclick="removeEditPollOptionField(this)"><i class="fas fa-trash"></i></button>
  `;
  container.appendChild(newGroup);

  // Enable all delete buttons
  container.querySelectorAll('.edit-poll-option-input-group button').forEach(btn => btn.disabled = false);
}

function removeEditPollOptionField(btn) {
  const container = document.getElementById('edit-poll-options-container');
  if (!container) return;

  const row = btn.closest('.edit-poll-option-input-group');
  row.remove();

  const groups = container.querySelectorAll('.edit-poll-option-input-group');
  groups.forEach((group, idx) => {
    group.querySelector('.input-group-text').textContent = idx + 1;
    const input = group.querySelector('.edit-poll-option-input');
    input.placeholder = `Option ${idx + 1}`;
    
    const deleteBtn = group.querySelector('button');
    if (groups.length <= 2) {
      deleteBtn.disabled = true;
    } else {
      deleteBtn.disabled = false;
    }
  });
}

async function submitEditPoll() {
  const id = document.getElementById('edit-poll-id').value;
  const title = document.getElementById('edit-poll-title').value.trim();
  const desc = document.getElementById('edit-poll-description').value.trim();
  const start = document.getElementById('edit-poll-start-time').value;
  const end = document.getElementById('edit-poll-end-time').value;
  const isAnon = document.getElementById('edit-poll-is-anonymous').checked;
  const showRes = document.getElementById('edit-poll-show-results').checked;
  const isActive = document.getElementById('edit-poll-is-active').checked;

  if (!title) {
    showToast('Please enter a poll title.', 'error');
    return;
  }
  if (!start || !end) {
    showToast('Please enter start and end times.', 'error');
    return;
  }

  const startDate = parseLocalDateTime(start);
  const endDate = parseLocalDateTime(end);

  if (!startDate || isNaN(startDate.getTime()) || !endDate || isNaN(endDate.getTime())) {
    showToast('Please enter valid start and end dates.', 'error');
    return;
  }

  if (startDate >= endDate) {
    showToast('End time must be after start time.', 'error');
    return;
  }

  const data = {
    title: title,
    description: desc,
    start_time: startDate.toISOString(),
    end_time: endDate.toISOString(),
    is_anonymous: isAnon,
    show_results: showRes,
    is_active: isActive
  };

  // Only read/send options if they were editable (i.e. addOptionBtn is visible)
  const addOptionBtn = document.getElementById('edit-add-option-btn');
  const optionsEditable = addOptionBtn && !addOptionBtn.classList.contains('d-none');
  
  if (optionsEditable) {
    const optionInputs = document.querySelectorAll('.edit-poll-option-input');
    const options = [];
    optionInputs.forEach(input => {
      const val = input.value.trim();
      if (val) options.push(val);
    });

    if (options.length < 2) {
      showToast('Please enter at least 2 voting options.', 'error');
      return;
    }
    data.options = options;
  }

  const btn = document.querySelector('#editPollModal .modal-footer .btn-primary');
  setButtonLoading(btn, true);

  try {
    const res = await api.put(`/polls/${id}/`, data);
    const result = await res.json();
    if (res.status === 200 && result.success) {
      showToast('Poll updated successfully!', 'success');
      const modalInstance = bootstrap.Modal.getInstance(document.getElementById('editPollModal'));
      if (modalInstance) modalInstance.hide();
      loadPolls();
    } else {
      let errMsg = 'Failed to update poll.';
      if (result.message) {
        errMsg = result.message;
      } else if (result && typeof result === 'object') {
        const errors = [];
        for (const [key, value] of Object.entries(result)) {
          const fieldName = key.replace('_', ' ');
          if (Array.isArray(value)) {
            errors.push(`${fieldName}: ${value.join(', ')}`);
          } else if (typeof value === 'string') {
            errors.push(`${fieldName}: ${value}`);
          }
        }
        if (errors.length > 0) {
          errMsg = errors.join('; ');
        }
      }
      showToast(errMsg, 'error');
    }
  } catch (err) {
    console.error('Update poll error:', err);
    showToast('An error occurred while saving poll.', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
}

// Export functions to window
window.resolveEmergencyAlert = resolveEmergencyAlert;
window.resolveFireFromModal = resolveFireFromModal;
window.switchPollsFilter = switchPollsFilter;
window.loadPolls = loadPolls;
window.resetPollForm = resetPollForm;
window.addPollOptionField = addPollOptionField;
window.removePollOptionField = removePollOptionField;
window.submitCreatePoll = submitCreatePoll;
window.deletePoll = deletePoll;
window.openEditPollModal = openEditPollModal;
window.addEditPollOptionField = addEditPollOptionField;
window.removeEditPollOptionField = removeEditPollOptionField;
window.submitEditPoll = submitEditPoll;
