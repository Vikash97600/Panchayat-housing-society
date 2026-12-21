// Resident Dashboard JavaScript - Debug Version
// ===============================================

// Console logging helper
const DEBUG = true;
function log(section, message, data = null) {
  if (DEBUG) {
    console.log(`[RESIDENT-${section}] ${message}`, data || '');
  }
}

// Global variables
let currentServiceId = null;
let selectedSlotId = null;

const residentState = {
  openIssues: 0,
  resolvedIssues: 0,
  nextBookingText: 'No upcoming bookings',
  upcomingBooking: null,
  errors: {
    dashboard: null
  }
};

function renderResidentActivity() {
  const openEl = document.getElementById('profile-open-complaints');
  const resolvedEl = document.getElementById('profile-resolved-complaints');
  const nextBookingEl = document.getElementById('profile-next-booking');

  if (openEl) openEl.textContent = Number.isFinite(residentState.openIssues) ? residentState.openIssues : '--';
  if (resolvedEl) resolvedEl.textContent = Number.isFinite(residentState.resolvedIssues) ? residentState.resolvedIssues : '--';
  if (nextBookingEl) nextBookingEl.textContent = residentState.nextBookingText;
}

function setResidentState(changes) {
  Object.keys(changes).forEach(key => {
    if (typeof changes[key] === 'object' && changes[key] !== null && !Array.isArray(changes[key]) && typeof residentState[key] === 'object') {
      residentState[key] = {
        ...residentState[key],
        ...changes[key]
      };
    } else {
      residentState[key] = changes[key];
    }
  });

  renderResidentActivity();
}

function updateComplaintKpis(complaints, userId) {
  if (!userId) return;

  const myComplaints = complaints.filter(c => {
    const submittedBy = c.submitted_by && typeof c.submitted_by === 'object' ? c.submitted_by.id : c.submitted_by;
    return String(submittedBy) === String(userId);
  });

  const openCount = myComplaints.filter(c => ['open', 'in_progress'].includes(String(c.status))).length;
  const resolvedCount = myComplaints.filter(c => ['resolved', 'closed'].includes(String(c.status))).length;

  setResidentState({
    openIssues: openCount,
    resolvedIssues: resolvedCount,
    errors: { dashboard: null }
  });

  const openEl = document.getElementById('profile-open-complaints');
  const dashboardOpenEl = document.getElementById('my-complaints-count');
  const resolvedEl = document.getElementById('profile-resolved-complaints');
  if (openEl) openEl.textContent = openCount;
  if (dashboardOpenEl) dashboardOpenEl.textContent = openCount;
  if (resolvedEl) resolvedEl.textContent = resolvedCount;
}

function normalizeBooking(b) {
  // Use flattened fields from BookingListSerializer
  const displayDate = b.slot_date;
  const startTime = b.start_time;
  const endTime = b.end_time;
  const serviceLabel = b.service_name || 'Service';
  
  // Create parsed date for sorting
  let parsedDate = null;
  if (displayDate) {
    if (startTime) {
      // Combine date and time
      parsedDate = new Date(`${displayDate}T${startTime}`);
    } else {
      parsedDate = new Date(displayDate);
    }
  }
  
  return {
    ...b,
    parsedDate,
    serviceLabel,
    displayDate,
    startTime,
    endTime
  };
}

function updateBookingKpi(bookings, userId) {
  if (!userId) return;

  const today = new Date();
  const myBookings = bookings
    .filter(b => {
      const residentId = b.resident && typeof b.resident === 'object' ? b.resident.id : b.resident;
      return String(residentId) === String(userId) && !['cancelled', 'completed'].includes(String(b.status));
    })
    .map(normalizeBooking)
    .filter(b => b.parsedDate && b.parsedDate >= today)
    .sort((a, b) => a.parsedDate - b.parsedDate);

  const nextBookingEl = document.getElementById('profile-next-booking');
  const dashboardNextEl = document.getElementById('next-booking');
  if (myBookings.length > 0) {
    const next = myBookings[0];
    
    // Format the booking text with date and time
    let nextText = `${next.serviceLabel} on ${formatDate(next.displayDate)}`;
    if (next.startTime && next.endTime) {
      const startTimeFormatted = next.startTime.substring(0, 5);
      const endTimeFormatted = next.endTime.substring(0, 5);
      nextText += ` at ${startTimeFormatted} - ${endTimeFormatted}`;
    } else if (next.startTime) {
      const startTimeFormatted = next.startTime.substring(0, 5);
      nextText += ` at ${startTimeFormatted}`;
    }
    
    setResidentState({
      nextBookingText: nextText,
      upcomingBooking: next,
      errors: { dashboard: null }
    });
    if (nextBookingEl) nextBookingEl.textContent = nextText;
    if (dashboardNextEl) dashboardNextEl.textContent = nextText;
    log('DASHBOARD', 'Next booking set:', nextText);
  } else {
    setResidentState({
      nextBookingText: 'No upcoming bookings',
      upcomingBooking: null,
      errors: { dashboard: null }
    });
    if (nextBookingEl) nextBookingEl.textContent = 'No upcoming bookings';
    log('DASHBOARD', 'No upcoming bookings found');
  }
}

// ============================================
// DOMContentLoaded - Main Initialization
// ============================================
document.addEventListener('DOMContentLoaded', () => {
  log('INIT', 'Starting resident dashboard initialization...');
  
  // Check authentication
  if (!requireAuth()) {
    log('AUTH', 'Not authenticated, redirecting to login');
    return;
  }
  
  // Check role
  const role = localStorage.getItem('panchayat_role');
  log('AUTH', 'User role:', role);
  if (role !== 'resident') {
    log('AUTH', 'Not a resident, redirecting to login');
    window.location.href = '/login/';
    return;
  }
  
  // Get user and display welcome message
  const user = auth.getUser();
  log('USER', 'Logged in user:', user);
  if (user) {
    const welcomeMsg = document.getElementById('welcome-msg');
    const flatInfo = document.getElementById('flat-info');
    const userAvatar = document.getElementById('user-avatar');
    
    if (welcomeMsg) {
      const firstName = user.first_name || user.full_name || user.username || 'User';
      welcomeMsg.textContent = getGreeting() + ', ' + firstName;
      log('USER', 'Welcome message set:', welcomeMsg.textContent);
    }
    if (flatInfo) {
      flatInfo.textContent = 'Flat ' + (user.flat_no || '-') + ', Wing ' + (user.wing || '-');
    }
    if (userAvatar) {
      const initial = (user.first_name || user.full_name || user.username || 'U').charAt(0).toUpperCase();
      userAvatar.textContent = initial;
    }
  }
  
  // Setup navigation event listeners
  setupNavigation();
  
  // Setup sub-tab navigation for complaints
  setupComplaintTabs();
  
  // Initialize all data modules
  initializeData();

  // Initialize Emergency Alert System
  connectEmergencyWebSocket();
  invalidateAlertSnapshot = watchActiveAlerts(alerts => {
    renderEmergencyLogs(alerts);
    const mine = alerts.find(a => String(a.user) === String(auth.getUser()?.id));
    if (mine && currentEmergencyAlertId !== mine.id) showActiveAlertState(mine);
    if (!mine && currentEmergencyAlertId) resetEmergencyUI();
  });

  // Complaint Camera Listeners
  document.getElementById('btn-start-complaint-camera')?.addEventListener('click', startComplaintCamera);
  document.getElementById('btn-capture-complaint-photo')?.addEventListener('click', captureComplaintPhoto);
  document.getElementById('btn-retake-complaint-photo')?.addEventListener('click', retakeComplaintPhoto);
  document.getElementById('complaint-form')?.addEventListener('reset', resetComplaintPhotoForm);

  document.getElementById('edit-profile-form')?.addEventListener('submit', saveProfile);
  
  log('INIT', 'Initialization complete');
});

// ============================================
// Navigation Setup
// ============================================
function setupNavigation() {
  log('NAV', 'Setting up navigation...');
  
  const navLinks = document.querySelectorAll('.sidebar .nav-link');
  log('NAV', 'Found nav links:', navLinks.length);
  
  navLinks.forEach((link, index) => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const tabId = link.dataset.tab;
      log('NAV', 'Clicked nav link:', tabId);
      if (tabId) {
        switchTab(tabId);
      }
    });
  });
}

// ============================================
// Complaint Sub-tabs Setup
// ============================================
function setupComplaintTabs() {
  log('COMPLAINT', 'Setting up complaint sub-tabs...');
  
  const subtabLinks = document.querySelectorAll('[data-subtab]');
  log('COMPLAINT', 'Found subtab links:', subtabLinks.length);
  
  subtabLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const subtab = link.dataset.subtab;
      log('COMPLAINT', 'Switching to subtab:', subtab);
      if (subtab !== 'text') {
        stopComplaintCamera();
      }
      
      // Update active state
      subtabLinks.forEach(l => {
        l.classList.remove('active');
        l.setAttribute('aria-selected', String(l === link));
      });
      link.classList.add('active');
      
      // Show/hide subtab content
      const contents = document.querySelectorAll('.subtab-content');
      contents.forEach(c => c.classList.add('d-none'));
      
      const targetContent = document.getElementById('subtab-' + subtab);
      if (targetContent) {
        targetContent.classList.remove('d-none');
      }
    });
  });
}

// ============================================
// Data Initialization
// ============================================
function initializeData() {
  log('DATA', 'Initializing data modules...');
  
  // Load all data in parallel
  Promise.allSettled([
    loadDashboard(),
    loadProfile(),
    loadProfileData(), // Load profile KPIs
    loadMyComplaints(),
    loadServices(),
    loadMyDues(),
    loadNotices()
  ]).then(() => {
    log('DATA', 'All data modules initialized');
    
    // Initialize Bylaw Chat
    if (typeof initBylawChat === 'function') {
      initBylawChat();
      log('DATA', 'Bylaw chat initialized');
    } else {
      console.error('initBylawChat function not found');
    }
    
    // Initialize Voice Recorder
    if (typeof initVoiceRecorder === 'function') {
      initVoiceRecorder(handleTranscript);
      log('DATA', 'Voice recorder initialized');
    } else {
      console.error('initVoiceRecorder function not found');
    }
  });
}

// ============================================
// Tab Switching
// ============================================
function switchTab(tabId) {
  log('TAB', 'Switching to tab:', tabId);
  if (tabId !== 'complaints') {
    stopComplaintCamera();
  }
  
  // Hide all tab contents
  const allTabs = document.querySelectorAll('.tab-content');
  allTabs.forEach(tab => {
    tab.classList.add('d-none');
    tab.classList.remove('active');
  });
  
  // Remove active from all nav links
  const allLinks = document.querySelectorAll('.sidebar .nav-link');
  allLinks.forEach(l => l.classList.remove('active'));
  
  // Show target tab
  const target = document.getElementById('tab-' + tabId);
  if (target) {
    target.classList.remove('d-none');
    target.classList.add('active');
    log('TAB', 'Tab activated:', target.id);
    
    // Load tab-specific data
    if (tabId === 'profile') {
      loadProfileData();
    } else if (tabId === 'mydues') {
      loadMyDues();
    }
  } else {
    log('TAB', 'Target tab not found:', 'tab-' + tabId);
  }
  
  // Activate nav link
  const activeLink = document.querySelector(`.sidebar [data-tab="${tabId}"]`);
  if (activeLink) {
    activeLink.classList.add('active');
  }
}

// ============================================
// Dashboard Loading
// ============================================
async function loadDashboard() {
  log('DASHBOARD', 'Loading dashboard...');
  const user = auth.getUser();
  
  if (!user) {
    log('DASHBOARD', 'No user found, skipping dashboard load');
    return;
  }
  
  const userId = user.id; // Store user ID for comparison
  
  try {
    // Load complaints
    const complaintsRes = await api.get('/complaints/');
    const complaintsData = await complaintsRes.json();
    const complaints = complaintsData.results || [];
    log('DASHBOARD', 'Complaints loaded:', complaints.length);

    updateComplaintKpis(complaints, userId);
    log('DASHBOARD', 'Complaint KPIs updated');
  } catch (e) {
    console.error('DASHBOARD', 'Error loading complaints:', e);
    setResidentState({
      openIssues: 0,
      resolvedIssues: 0,
      errors: { dashboard: e.message || 'Failed to load complaints' }
    });
  }
  
  try {
    // Load bookings
    const bookingsRes = await api.get('/services/bookings/');
    const bookingsData = await bookingsRes.json();
    const bookings = bookingsData.results || [];
    log('DASHBOARD', 'Bookings loaded:', bookings.length);

    updateBookingKpi(bookings, userId);
  } catch (e) {
    console.error('DASHBOARD', 'Error loading bookings:', e);
    setResidentState({
      nextBookingText: 'No upcoming bookings',
      upcomingBooking: null,
      errors: { dashboard: e.message || 'Failed to load bookings' }
    });
  }
  
  try {
    // Load notices
    const noticesRes = await api.get('/notices/');
    const noticesData = await noticesRes.json();
    const notices = noticesData.results || [];
    log('DASHBOARD', 'Notices loaded:', notices.length);
    
    const latestNoticeEl = document.getElementById('latest-notice');
    if (latestNoticeEl) {
      if (notices.length > 0) {
        const title = notices[0].title || '';
        latestNoticeEl.textContent = title.length > 15 ? title.substring(0, 15) + '...' : title;
        log('DASHBOARD', 'Latest notice set:', notices[0].title);
      } else {
        latestNoticeEl.textContent = 'None';
      }
    }
  } catch (e) {
    console.error('DASHBOARD', 'Error loading notices:', e);
    const latestNoticeEl = document.getElementById('latest-notice');
    if (latestNoticeEl) latestNoticeEl.textContent = '-';
  }
  
  try {
    // Check dues
    const duesRes = await api.get('/finance/dues/me/');
    const duesData = await duesRes.json();
    const dues = duesData.results || [];
    log('DASHBOARD', 'Dues loaded:', dues.length);
    
    const currentMonth = new Date().toISOString().slice(0, 7);
    const currentDue = dues.find(d => d.month && d.month.startsWith(currentMonth));
    
    if (currentDue && !currentDue.is_paid) {
      const alertEl = document.getElementById('dues-alert');
      const alertText = document.getElementById('dues-alert-text');
      if (alertEl && alertText) {
        alertEl.classList.remove('d-none');
        alertText.textContent = 'You have ₹' + (currentDue.amount || 0) + ' pending for ' + 
          new Date().toLocaleDateString('en-IN', { month: 'long' }) + '.';
        log('DASHBOARD', 'Dues alert shown');
      }
    }
    
    log('DASHBOARD', 'Dashboard loaded successfully');
  } catch (e) {
    console.error('DASHBOARD', 'Error loading dashboard:', e);
  }
}

// ============================================
// Profile Data Loading (for KPIs)
// ============================================
async function loadProfileData() {
  log('PROFILE-DATA', 'Loading profile KPI data...');
  const user = auth.getUser();
  
  if (!user) {
    log('PROFILE-DATA', 'No user found, skipping profile data load');
    return;
  }
  
  const userId = user.id;
  
  try {
    // Load complaints for KPIs
    log('PROFILE-DATA', 'Loading complaints for KPIs...');
    const complaintsRes = await api.get('/complaints/');
    const complaintsData = await complaintsRes.json();
    const complaints = complaintsData.results || [];
    log('PROFILE-DATA', 'Complaints loaded for profile:', complaints.length);
    
    updateComplaintKpis(complaints, userId);
    log('PROFILE-DATA', 'Complaint KPIs updated for profile');
  } catch (e) {
    console.error('PROFILE-DATA', 'Error loading complaints for profile:', e);
    setResidentState({
      openIssues: 0,
      resolvedIssues: 0,
      errors: { dashboard: e.message || 'Failed to load complaints' }
    });
  }
  
  try {
    // Load bookings for KPIs
    log('PROFILE-DATA', 'Loading bookings for KPIs...');
    const bookingsRes = await api.get('/services/bookings/');
    const bookingsData = await bookingsRes.json();
    const bookings = bookingsData.results || [];
    log('PROFILE-DATA', 'Bookings loaded for profile:', bookings.length);
    
    updateBookingKpi(bookings, userId);
    log('PROFILE-DATA', 'Booking KPIs updated for profile');
  } catch (e) {
    console.error('PROFILE-DATA', 'Error loading bookings for profile:', e);
    setResidentState({
      nextBookingText: 'No upcoming bookings',
      upcomingBooking: null,
      errors: { dashboard: e.message || 'Failed to load bookings' }
    });
  }
  
  log('PROFILE-DATA', 'Profile KPI data loading complete');
}

// ============================================
// Complaint Camera Capture
// ============================================
let complaintStream = null;

async function startComplaintCamera() {
  log('CAMERA', 'Starting camera...');
  try {
    complaintStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' } });
    const video = document.getElementById('complaint-video-stream');
    const placeholder = document.getElementById('complaint-camera-placeholder');
    const startBtn = document.getElementById('btn-start-complaint-camera');
    const captureBtn = document.getElementById('btn-capture-complaint-photo');
    const retakeBtn = document.getElementById('btn-retake-complaint-photo');
    
    if (video) {
      video.srcObject = complaintStream;
      video.classList.remove('d-none');
    }
    if (placeholder) {
      placeholder.classList.add('d-none');
    }
    if (startBtn) startBtn.classList.add('d-none');
    if (captureBtn) captureBtn.classList.remove('d-none');
    if (retakeBtn) retakeBtn.classList.add('d-none');
  } catch (err) {
    console.error('Camera access error:', err);
    showToast('Failed to access camera. Please check permissions.', 'error');
  }
}

function captureComplaintPhoto() {
  log('CAMERA', 'Capturing photo...');
  const video = document.getElementById('complaint-video-stream');
  const canvas = document.getElementById('complaint-photo-canvas');
  const preview = document.getElementById('complaint-photo-preview');
  const captureBtn = document.getElementById('btn-capture-complaint-photo');
  const retakeBtn = document.getElementById('btn-retake-complaint-photo');
  const input = document.getElementById('complaint-photo-base64');
  const container = document.getElementById('complaint-camera-container');
  
  if (video && canvas && preview) {
    const context = canvas.getContext('2d');
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    
    const base64Data = canvas.toDataURL('image/jpeg', 0.85);
    if (input) {
      input.value = base64Data;
    }
    
    preview.src = base64Data;
    preview.classList.remove('d-none');
    if (container) container.classList.add('d-none');
    
    if (captureBtn) captureBtn.classList.add('d-none');
    if (retakeBtn) retakeBtn.classList.remove('d-none');
    
    stopComplaintCamera();
  }
}

function retakeComplaintPhoto() {
  log('CAMERA', 'Retaking photo...');
  const preview = document.getElementById('complaint-photo-preview');
  const container = document.getElementById('complaint-camera-container');
  const captureBtn = document.getElementById('btn-capture-complaint-photo');
  const retakeBtn = document.getElementById('btn-retake-complaint-photo');
  const input = document.getElementById('complaint-photo-base64');
  
  if (preview) {
    preview.src = '';
    preview.classList.add('d-none');
  }
  if (container) {
    container.classList.remove('d-none');
  }
  if (input) {
    input.value = '';
  }
  if (retakeBtn) {
    retakeBtn.classList.add('d-none');
  }
  
  startComplaintCamera();
}

function stopComplaintCamera() {
  log('CAMERA', 'Stopping camera...');
  if (complaintStream) {
    complaintStream.getTracks().forEach(track => track.stop());
    complaintStream = null;
  }
  const video = document.getElementById('complaint-video-stream');
  if (video) {
    video.srcObject = null;
    video.classList.add('d-none');
  }
  const placeholder = document.getElementById('complaint-camera-placeholder');
  if (placeholder) {
    placeholder.classList.remove('d-none');
  }
  const startBtn = document.getElementById('btn-start-complaint-camera');
  const captureBtn = document.getElementById('btn-capture-complaint-photo');
  const retakeBtn = document.getElementById('btn-retake-complaint-photo');
  if (startBtn) startBtn.classList.remove('d-none');
  if (captureBtn) captureBtn.classList.add('d-none');
  if (retakeBtn) retakeBtn.classList.add('d-none');
}

function resetComplaintPhotoForm() {
  stopComplaintCamera();
  const preview = document.getElementById('complaint-photo-preview');
  if (preview) {
    preview.src = '';
    preview.classList.add('d-none');
  }
  const container = document.getElementById('complaint-camera-container');
  if (container) {
    container.classList.remove('d-none');
  }
  const input = document.getElementById('complaint-photo-base64');
  if (input) {
    input.value = '';
  }
}

// ============================================
// Complaint Form Handling
// ============================================
document.getElementById('complaint-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  log('COMPLAINT', 'Form submitted');
  
  const titleInput = document.getElementById('complaint-title');
  const categoryInput = document.getElementById('complaint-category');
  const priorityInput = document.getElementById('complaint-priority');
  const descInput = document.getElementById('complaint-desc');
  const photoInput = document.getElementById('complaint-photo-base64');
  
  const data = {
    title: titleInput?.value?.trim() || '',
    category: categoryInput?.value || 'other',
    priority: priorityInput?.value || 'medium',
    description: descInput?.value?.trim() || '',
    proof_image: photoInput?.value || null
  };
  
  log('COMPLAINT', 'Form data:', data);
  
  if (!data.title) {
    showToast('Please enter a title', 'error');
    return;
  }
  
  if (!data.category) {
    showToast('Please select a category', 'error');
    return;
  }
  
  const btn = e.target.querySelector('button[type="submit"]');
  setButtonLoading(btn, true);
  
  try {
    const res = await api.post('/complaints/', data);
    const result = await res.json();
    log('COMPLAINT', 'Response:', result);
    
    if (result.success) {
      showToast('Complaint submitted successfully', 'success');
      e.target.reset();
      resetComplaintPhotoForm();
      await Promise.all([loadMyComplaints(), loadDashboard()]);
      // Switch to list view
      const listLink = document.querySelector('[data-subtab="list"]');
      if (listLink) listLink.click();
    } else {
      showToast(result.message || 'Failed to submit complaint', 'error');
    }
  } catch (e) {
    console.error('COMPLAINT', 'Submit error:', e);
    showToast('Failed to submit complaint', 'error');
  }
  
  setButtonLoading(btn, false);
});

// ============================================
// Voice Complaint Handler
// ============================================
function handleTranscript(data) {
  log('VOICE', 'Transcript received:', data);
  
  const transcriptEl = document.getElementById('voice-transcript');
  const submitBtn = document.getElementById('submit-voice-complaint');
  
  if (transcriptEl) {
    transcriptEl.textContent = data.transcript || '';
    transcriptEl.dataset.transcript = data.transcript || '';
  }
  
  if (submitBtn) {
    submitBtn.disabled = false;
  }
  
  showToast('Voice transcribed! Review and submit.', 'success');
}

// ============================================
// Priority Selection
// ============================================
function selectPriority(element) {
  document.querySelectorAll('.priority-option').forEach(opt => {
    opt.classList.remove('selected');
    opt.setAttribute('aria-pressed', String(opt === element));
  });
  element.classList.add('selected');
  const input = document.getElementById('complaint-priority');
  if (input && element.dataset.value) {
    input.value = element.dataset.value;
  }
}

// ============================================
// Voice Complaint Categorization (Fallback)
// ============================================
async function categorizeVoiceComplaint(transcript) {
  const categories = ['plumbing', 'electrical', 'lift', 'parking', 'noise', 'cleanliness', 'security', 'other'];
  const lower = transcript.toLowerCase();
  
  let category = 'other';
  let priority = 'medium';
  let title = 'Voice Complaint';
  
  if (lower.includes('tap') || lower.includes('pipe') || lower.includes('leak') || 
      lower.includes('water') || lower.includes('drain') || lower.includes('bathroom')) {
    category = 'plumbing';
    title = 'Plumbing Issue';
  } else if (lower.includes('light') || lower.includes('fan') || lower.includes('power') || 
             lower.includes('electric') || lower.includes('wire') || lower.includes('socket')) {
    category = 'electrical';
    title = 'Electrical Issue';
  } else if (lower.includes('lift') || lower.includes('elevator')) {
    category = 'lift';
    title = 'Lift Malfunction';
  } else if (lower.includes('car') || lower.includes('parking') || lower.includes('vehicle')) {
    category = 'parking';
    title = 'Parking Issue';
  } else if (lower.includes('noise') || lower.includes('loud') || lower.includes('party') || lower.includes('music')) {
    category = 'noise';
    title = 'Noise Complaint';
  } else if (lower.includes('dirty') || lower.includes('garbage') || lower.includes('clean')) {
    category = 'cleanliness';
    title = 'Cleanliness Issue';
  } else if (lower.includes('security') || lower.includes('guard') || lower.includes('entry')) {
    category = 'security';
    title = 'Security Issue';
  }
  
  if (lower.includes('urgent') || lower.includes('emergency') || lower.includes('danger')) {
    priority = 'urgent';
  } else if (lower.includes('slow') || lower.includes('minor')) {
    priority = 'low';
  }
  
  return { title, category, priority, reason: 'Local keyword analysis' };
}

// ============================================
// Submit Voice Complaint
// ============================================
document.getElementById('submit-voice-complaint')?.addEventListener('click', async () => {
  const transcriptEl = document.getElementById('voice-transcript');
  const transcript = transcriptEl?.dataset?.transcript || transcriptEl?.textContent || '';
  
  if (!transcript || transcript === 'Recording transcript will appear here...') {
    showToast('No voice transcript found. Please record first.', 'error');
    return;
  }
  
  const btn = document.getElementById('submit-voice-complaint');
  setButtonLoading(btn, true);
  showToast('Analyzing complaint...', 'info');
  
  const categorized = await categorizeVoiceComplaint(transcript);
  
  const data = {
    title: categorized.title,
    category: categorized.category,
    priority: categorized.priority,
    description: transcript,
    ai_transcript: transcript,
    language: 'en'
  };
  
  log('VOICE', 'Submitting voice complaint:', data);
  
  try {
    const res = await api.post('/complaints/', data);
    const result = await res.json();
    log('VOICE', 'Response:', result);
    
    if (result.success) {
      showToast(`Complaint submitted as "${categorized.category}"!`, 'success');
      if (transcriptEl) {
        transcriptEl.textContent = 'Recording transcript will appear here...';
        delete transcriptEl.dataset.transcript;
      }
      if (btn) btn.disabled = true;
      loadMyComplaints();
      switchTab('complaints');
      // Switch to list view
      setTimeout(() => {
        const listLink = document.querySelector('[data-subtab="list"]');
        if (listLink) listLink.click();
      }, 500);
    } else {
      showToast(result.message || 'Failed to submit', 'error');
    }
  } catch (e) {
    console.error('VOICE', 'Submit error:', e);
    showToast('Failed to submit complaint', 'error');
  }
  
  setButtonLoading(btn, false);
});

// ============================================
// Load My Complaints
// ============================================
async function loadMyComplaints(filter = 'all') {
  log('COMPLAINTS', 'Loading complaints with filter:', filter);
  
  const user = auth.getUser();
  let complaints = [];
  
  try {
    const res = await api.get('/complaints/');
    const data = await res.json();
    if (res.ok && data.results) {
      complaints = data.results;
    }
    log('COMPLAINTS', 'API Response:', data);
  } catch (e) {
    console.error('COMPLAINTS', 'Error loading complaints:', e);
  }

  // Handle both string and number comparison for user ID
  const userId = user ? user.id : null;
  const myComplaints = complaints.filter(c => {
    const submittedBy = c.submitted_by && typeof c.submitted_by === 'object' ? c.submitted_by.id : c.submitted_by;
    return String(submittedBy) === String(userId);
  });
  log('COMPLAINTS', 'My complaints:', myComplaints.length);
  
  const container = document.getElementById('my-complaints-list');
  if (!container) {
    log('COMPLAINTS', 'Container not found');
    return;
  }
  
  // Filter
  let filteredComplaints = myComplaints;
  if (filter === 'open') {
    filteredComplaints = myComplaints.filter(c => c.status === 'open');
  } else if (filter === 'in_progress') {
    filteredComplaints = myComplaints.filter(c => c.status === 'in_progress');
  } else if (filter === 'resolved') {
    filteredComplaints = myComplaints.filter(c => c.status === 'resolved');
  }
  
  // Build HTML
  let html = `
    <div class="filter-tabs">
      <button class="filter-tab ${filter === 'all' ? 'active' : ''}" onclick="filterComplaints('all')">
        <i class="fas fa-list me-1"></i> All (${myComplaints.length})
      </button>
      <button class="filter-tab ${filter === 'open' ? 'active' : ''}" onclick="filterComplaints('open')">
        <i class="fas fa-exclamation-circle me-1"></i> Open (${myComplaints.filter(c => c.status === 'open').length})
      </button>
      <button class="filter-tab ${filter === 'in_progress' ? 'active' : ''}" onclick="filterComplaints('in_progress')">
        <i class="fas fa-spinner me-1"></i> In Progress (${myComplaints.filter(c => c.status === 'in_progress').length})
      </button>
      <button class="filter-tab ${filter === 'resolved' ? 'active' : ''}" onclick="filterComplaints('resolved')">
        <i class="fas fa-check-circle me-1"></i> Resolved (${myComplaints.filter(c => c.status === 'resolved').length})
      </button>
    </div>
  `;
  
  if (filteredComplaints.length === 0) {
    html += `
      <div class="empty-state">
        <div class="empty-state-icon">
          <i class="fas fa-ticket-alt"></i>
        </div>
        <h4>No Complaints</h4>
        <p>${filter === 'all' ? "You haven't filed any complaints yet" : "No complaints in this category"}</p>
        ${filter === 'all' ? `
        <button class="btn btn-primary" onclick="switchTab('complaints'); document.querySelector('[data-subtab=\\'text\\']').click();">
          <i class="fas fa-plus"></i> File a Complaint
        </button>
        ` : ''}
      </div>
    `;
    container.innerHTML = html;
    return;
  }
  
  const categoryLabels = {
    plumbing: 'Plumbing',
    electrical: 'Electrical',
    lift: 'Lift',
    parking: 'Parking',
    noise: 'Noise',
    cleanliness: 'Cleanliness',
    security: 'Security',
    other: 'Other'
  };
  
  html += '<div style="display:flex;flex-direction:column;gap:12px;">';
  html += filteredComplaints.map(c => {
    const statusLabel = c.status === 'open' ? 'Open' : c.status === 'in_progress' ? 'In Progress' : 'Resolved';
    const canEdit = c.status === 'open' || c.status === 'in_progress';
    const buttons = canEdit ? `
      <div class="mt-3 pt-3 border-top d-flex gap-2">
        <button onclick="openEditComplaint(${c.id})" class="btn btn-sm btn-primary flex-fill">
          <i class="fas fa-edit me-1"></i> Edit
        </button>
        <button onclick="deleteComplaint(${c.id})" class="btn btn-sm btn-danger flex-fill">
          <i class="fas fa-trash me-1"></i> Delete
        </button>
      </div>
    ` : '';
    return `
      <div class="complaint-card" style="border-left:4px solid ${c.status==='open'?'#dc3545':c.status==='in_progress'?'#ffc107':'#198754'};">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px;">
          <div>
            <strong>${c.title || 'Untitled'}</strong>
            <span style="color:#6c757d;font-size:12px;margin-left:8px;">#${c.id}</span>
          </div>
          <span style="padding:3px 8px;border-radius:12px;font-size:12px;background:${c.priority==='urgent'?'#dc3545':c.priority==='medium'?'#ffc107':'#6c757d'};color:white;">${c.priority || 'medium'}</span>
        </div>
        ${c.description ? `<p style="color:#6c757d;font-size:14px;margin:8px 0;">${(c.description || '').substring(0,80)}${c.description.length > 80 ? '...' : ''}</p>` : ''}
        ${c.proof_image ? `
        <div style="margin: 8px 0;">
          <button type="button" class="btn btn-primary" onclick="showComplaintPhotoModal('${c.proof_image}', '${c.title.replace(/'/g, "\\'")}')" style="font-size:11px; padding: 4px 8px; border-radius: 4px; display: inline-flex; align-items: center; gap: 4px;">
            <i class="fas fa-image"></i> View Proof
          </button>
        </div>
        ` : ''}
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#6c757d;">
          <span>${categoryLabels[c.category] || 'Other'}</span>
          <span>${formatDate(c.created_at)}</span>
          <span style="padding:3px 8px;border-radius:12px;background:${c.status==='open'?'#cff4fc':c.status==='in_progress'?'#fff3cd':'#d1e7dd'};color:${c.status==='open'?'#055160':c.status==='in_progress'?'#664d03':'#0f5132'};">${statusLabel}</span>
        </div>
        ${buttons}
      </div>
    `;
  }).join('');
  html += '</div>';
  
  container.innerHTML = html;
  log('COMPLAINTS', 'Complaints rendered');
}

function filterComplaints(filter) {
  log('COMPLAINTS', 'Filtering:', filter);
  loadMyComplaints(filter);
}

// ============================================
// Load Services
// ============================================
async function loadServices() {
  log('SERVICES', 'Loading services...');
  
  const grid = document.getElementById('services-grid');
  if (!grid) {
    log('SERVICES', 'Grid not found');
    return;
  }
  
  grid.innerHTML = '<div class="text-center py-4"><div class="spinner"></div></div>';
  
  try {
    const res = await api.get('/services/');
    const data = await res.json();
    const services = (data.results || []).filter(s => s.is_active !== false);
    log('SERVICES', 'Services loaded:', services.length);
    
    if (services.length === 0) {
      grid.innerHTML = `
        <div class="empty-state">
          <i class="fas fa-tools empty-state-icon"></i>
          <h4>No Services</h4>
          <p>No services available at the moment</p>
        </div>
      `;
      return;
    }
    
    grid.innerHTML = services.map(s => `
      <div class="service-card">
        <div class="service-icon">
          <i class="fas fa-tools"></i>
        </div>
        <h5>${s.name || 'Service'}</h5>
        <p class="text-muted">${s.description || 'No description'}</p>
        <div class="d-flex justify-content-between align-items-center">
          <span class="font-semibold">₹${s.price_per_slot || 0}</span>
          <button class="btn btn-primary btn-sm" onclick="openBookingModal(${s.id})">
            <i class="fas fa-calendar-plus"></i> Book Now
          </button>
        </div>
      </div>
    `).join('');
    
    // Load bookings
    const user = auth.getUser();
    let allBookings = [];
    try {
      const bookingsRes = await api.get('/services/bookings/');
      const bookingsData = await bookingsRes.json();
      if (bookingsData.results) allBookings = bookingsData.results;
    } catch (e) {
      console.error('Error loading bookings:', e);
    }
    
    const myBookings = allBookings.filter(b => {
      const residentId = b.resident && typeof b.resident === 'object' ? b.resident.id : b.resident;
      return String(residentId) === String(user.id);
    });
    updateBookingKpi(allBookings, user.id);
    const tbody = document.getElementById('my-bookings-tbody');
    if (tbody) {
      if (myBookings.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-4">No bookings yet</td></tr>';
      } else {
        const statusBadgeClass = {
          'pending': 'warning',
          'confirmed': 'primary',
          'informed': 'info',
          'completed': 'success',
          'cancelled': 'danger'
        };
        tbody.innerHTML = myBookings.map(b => `
          <tr>
            <td data-label="Service">${b.service_name || 'Service'}</td>
            <td data-label="Date">${b.slot_date || '-'}</td>
            <td data-label="Time">${b.start_time || '-'} - ${b.end_time || '-'}</td>
            <td data-label="Status"><span class="badge bg-${statusBadgeClass[b.status] || 'secondary'}">${b.status}</span></td>
            <td data-label="Booking">${b.status !== 'cancelled' && b.status !== 'completed' ? `<button class="btn btn-sm btn-danger" onclick="cancelBooking(${b.id})"><i class="fas fa-times"></i> Cancel</button>` : '-'}</td>
          </tr>
        `).join('');
      }
    }
    
    log('SERVICES', 'Services rendered');
  } catch (e) {
    console.error('SERVICES', 'Error:', e);
    grid.innerHTML = '<div class="text-center text-danger py-4">Failed to load services</div>';
  }
}

// ============================================
// Booking Modal
// ============================================

// Slots contain wall-clock times, unlike the timestamps formatted by api.js.
function formatResidentSlotTime(timeStr) {
  if (!timeStr) return '';
  const parts = timeStr.split(':');
  let hour = parseInt(parts[0], 10);
  const min = parts[1];
  const ampm = hour >= 12 ? 'PM' : 'AM';
  hour = hour % 12;
  hour = hour ? hour : 12;
  return `${hour}:${min} ${ampm}`;
}

function openBookingModal(serviceId) {
  log('BOOKING', 'Opening modal for service:', serviceId);
  currentServiceId = serviceId;
  selectedSlotId = null;
  
  const slotsEl = document.getElementById('available-slots');
  if (slotsEl) slotsEl.innerHTML = '<div class="text-center py-3"><div class="spinner"></div></div>';
  
  const confirmBtn = document.getElementById('confirm-booking');
  if (confirmBtn) confirmBtn.disabled = true;
  
  // Reset notes textarea
  const notesTextarea = document.getElementById('booking-notes');
  if (notesTextarea) notesTextarea.value = '';
  
  // Set date input values
  const dateInput = document.getElementById('booking-date');
  if (dateInput) {
    const today = new Date().toISOString().split('T')[0];
    dateInput.min = today;
    dateInput.value = today;
  }
  
  const modal = document.getElementById('bookingModal');
  if (modal) {
    const bsModal = new bootstrap.Modal(modal);
    bsModal.show();
  }
  
  // Trigger slots load for today automatically
  if (dateInput) {
    setTimeout(() => {
      dateInput.dispatchEvent(new Event('change'));
    }, 150);
  }
}

document.getElementById('booking-date')?.addEventListener('change', async (e) => {
  const date = e.target.value;
  if (!date || !currentServiceId) return;
  
  log('BOOKING', 'Date selected:', date, 'Service:', currentServiceId);
  
  const slotsEl = document.getElementById('available-slots');
  const confirmBtn = document.getElementById('confirm-booking');
  
  if (slotsEl) slotsEl.innerHTML = '<div class="text-center py-3"><div class="spinner"></div></div>';
  if (confirmBtn) confirmBtn.disabled = true;
  selectedSlotId = null;
  
  try {
    const res = await api.get(`/services/${currentServiceId}/slots/?date=${date}`);
    const data = await res.json();
    const slots = data.results || [];
    log('BOOKING', 'Slots loaded:', slots.length);
    
    if (slots.length === 0) {
      if (slotsEl) slotsEl.innerHTML = '<p class="text-muted col-span-full py-3 text-center">No slots scheduled for this date</p>';
      return;
    }
    
    if (slotsEl) {
      slotsEl.innerHTML = slots.map(s => {
        const startTimeStr = formatResidentSlotTime(s.start_time);
        const endTimeStr = formatResidentSlotTime(s.end_time);
        const isBooked = s.is_booked || !s.is_available;
        
        return `
          <button type="button" class="slot-btn" aria-pressed="false" data-slot-id="${s.id}" ${isBooked ? 'disabled' : ''}>
            <i class="fas ${isBooked ? 'fa-lock' : 'fa-clock'} mb-1" style="font-size: 1.1rem; opacity: 0.8;"></i>
            <span>${startTimeStr}</span>
            <span style="font-size: 0.75rem; opacity: 0.75;">to ${endTimeStr}</span>
            <span class="slot-status-indicator mt-1" style="color: ${isBooked ? 'var(--text-muted)' : '#10b981'};">
              ${isBooked ? 'Booked' : 'Available'}
            </span>
          </button>
        `;
      }).join('');
      
      // Bind click events to slot buttons
      document.querySelectorAll('.slot-btn:not(:disabled)').forEach(btn => {
        btn.addEventListener('click', (event) => {
          // Remove selected class from all slot buttons
          document.querySelectorAll('.slot-btn.selected').forEach(b => {
            b.classList.remove('selected');
            b.setAttribute('aria-pressed', 'false');
            b.querySelector('.slot-status-indicator').textContent = 'Available';
          });
          
          const clickedBtn = event.currentTarget;
          clickedBtn.classList.add('selected');
          clickedBtn.setAttribute('aria-pressed', 'true');
          clickedBtn.querySelector('.slot-status-indicator').textContent = 'Selected';
          selectedSlotId = clickedBtn.getAttribute('data-slot-id');
          
          if (confirmBtn) confirmBtn.disabled = false;
          log('BOOKING', 'Slot selected:', selectedSlotId);
        });
      });
    }
  } catch (e) {
    console.error('BOOKING', 'Error loading slots:', e);
    if (slotsEl) slotsEl.innerHTML = '<p class="text-danger col-span-full py-3 text-center">Failed to load slots</p>';
  }
});

document.getElementById('confirm-booking')?.addEventListener('click', async () => {
  if (!selectedSlotId) {
    showToast('Please select a time slot', 'error');
    return;
  }
  
  const btn = document.getElementById('confirm-booking');
  setButtonLoading(btn, true);
  
  const notesText = document.getElementById('booking-notes')?.value || '';
  
  try {
    const res = await api.post('/services/bookings/', { 
      slot: selectedSlotId,
      notes: notesText 
    });
    const result = await res.json();
    log('BOOKING', 'Create response:', result);
    
    if (result.success !== false && (res.status === 201 || result.id)) {
      showToast('Booking confirmed successfully!', 'success');
      const modal = document.getElementById('bookingModal');
      if (modal) {
        const bsModal = bootstrap.Modal.getInstance(modal);
        if (bsModal) bsModal.hide();
      }
      await Promise.all([loadDashboard(), loadServices()]);
    } else {
      showToast(result.message || 'Booking failed: Slot might already be booked.', 'error');
      // Reload slots to refresh state
      const dateInput = document.getElementById('booking-date');
      if (dateInput) dateInput.dispatchEvent(new Event('change'));
    }
  } catch (e) {
    console.error('BOOKING', 'Error:', e);
    showToast('Booking failed. Please try again.', 'error');
  }
  
  setButtonLoading(btn, false);
});

async function cancelBooking(bookingId) {
  if (!confirm('Cancel this booking?')) return;
  
  log('BOOKING', 'Cancelling booking:', bookingId);
  
  try {
    const res = await api.put(`/services/bookings/${bookingId}/cancel/`);
    if (res.ok) {
      showToast('Booking cancelled', 'success');
      loadServices();
    }
  } catch (e) {
    console.error('BOOKING', 'Cancel error:', e);
    showToast('Failed to cancel booking', 'error');
  }
}

// ============================================
// Load My Dues
// ============================================
async function loadMyDues() {
  log('DUES', 'Loading dues...');
  
  let dues = [];
  try {
    const res = await api.get('/finance/dues/me/');
    const data = await res.json();
    if (res.ok && data.results) {
      dues = data.results;
    }
    log('DUES', 'Dues loaded:', dues.length);
  } catch (e) {
    console.error('DUES', 'Error:', e);
  }
  
  const currentMonth = new Date().toISOString().slice(0, 7);
  let currentDue = dues.find(d => d.month && d.month.startsWith(currentMonth));
  if (!currentDue && dues.length > 0) {
    currentDue = dues[0];
  }
  
  const amountEl = document.getElementById('current-amount');
  const statusEl = document.getElementById('current-status');
  
  if (amountEl && statusEl) {
    if (currentDue) {
      amountEl.textContent = '₹' + Number(currentDue.amount).toLocaleString('en-IN', { minimumFractionDigits: 2 });
      if (currentDue.is_paid) {
        statusEl.textContent = 'Paid';
        statusEl.className = 'badge';
        statusEl.style.fontSize = '14px';
        statusEl.style.padding = '8px 16px';
        statusEl.style.background = 'rgba(255, 255, 255, 0.25)';
        statusEl.style.color = 'white';
        const card = statusEl.closest('.card');
        if (card) {
          card.style.background = 'linear-gradient(135deg, #10b981, #059669)';
          card.style.color = 'white';
        }
      } else {
        statusEl.textContent = 'Unpaid';
        statusEl.className = 'badge';
        statusEl.style.fontSize = '14px';
        statusEl.style.padding = '8px 16px';
        statusEl.style.background = 'rgba(255, 255, 255, 0.25)';
        statusEl.style.color = 'white';
        const card = statusEl.closest('.card');
        if (card) {
          card.style.background = 'var(--gradient-primary)';
          card.style.color = 'white';
        }
      }
    } else {
      amountEl.textContent = '₹0';
      statusEl.textContent = 'No dues';
      statusEl.className = 'badge';
      statusEl.style.fontSize = '14px';
      statusEl.style.padding = '8px 16px';
      statusEl.style.background = 'rgba(255, 255, 255, 0.25)';
      statusEl.style.color = 'white';
      const card = statusEl.closest('.card');
      if (card) {
        card.style.background = 'var(--gradient-primary)';
        card.style.color = 'white';
      }
    }
  }
  
  // Show localized tab dues alert if pending
  const alertEl = document.getElementById('mydues-alert');
  const alertText = document.getElementById('mydues-alert-text');
  if (alertEl && alertText) {
    if (currentDue && !currentDue.is_paid) {
      alertEl.classList.remove('d-none');
      const dueMonthName = currentDue.month ? new Date(currentDue.month).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' }) : new Date().toLocaleDateString('en-IN', { month: 'long', year: 'numeric' });
      alertText.innerHTML = `You have a pending maintenance payment of <strong>₹${Number(currentDue.amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}</strong> for the month of <strong>${dueMonthName}</strong>.`;
    } else {
      alertEl.classList.add('d-none');
    }
  }
  
  const pendingDues = dues.filter(d => !d.is_paid);
  const paidDues = dues.filter(d => d.is_paid);
  
  const pendingTbody = document.getElementById('pending-dues-tbody');
  if (pendingTbody) {
    if (pendingDues.length === 0) {
      pendingTbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-4"><i class="fas fa-check-circle text-success me-1"></i> No pending dues! All clear.</td></tr>';
    } else {
      pendingTbody.innerHTML = pendingDues.map(d => `
        <tr class="align-middle animate__animated animate__fadeIn">
          <td data-label="Month" class="ps-4 font-semibold">${d.month ? new Date(d.month).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' }) : '-'}</td>
          <td data-label="Amount due" class="font-bold">₹${Number(d.amount).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
          <td data-label="Status"><span class="badge bg-danger-light text-danger" style="padding: 6px 12px; font-weight: 600;">Unpaid</span></td>
          <td data-label="Payment" class="pe-4 text-end">
            <span class="text-xs text-muted font-medium"><i class="fas fa-info-circle me-1"></i> Contact Secretary to confirm payment</span>
          </td>
        </tr>
      `).join('');
    }
  }
  
  const paidTbody = document.getElementById('paid-invoices-tbody');
  if (paidTbody) {
    if (paidDues.length === 0) {
      paidTbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted py-4">No paid invoices found.</td></tr>';
    } else {
      paidTbody.innerHTML = paidDues.map(d => {
        const inv = d.invoice;
        const invoiceNum = inv ? inv.invoice_number : 'INV-2026-PEND';
        const downloadBtn = inv ? `
          <button onclick="downloadInvoice(${inv.id}, '${inv.invoice_number}')" class="btn btn-outline-primary btn-sm rounded-pill font-semibold">
            <i class="fas fa-file-pdf me-1 text-danger"></i> Download PDF
          </button>
        ` : `<span class="text-xs text-muted"><i class="fas fa-spinner fa-spin me-1"></i> Generating PDF</span>`;
        
        return `
          <tr class="align-middle animate__animated animate__fadeIn">
            <td data-label="Invoice" class="ps-4 font-bold text-primary">${invoiceNum}</td>
            <td data-label="Period" class="font-medium">${d.month ? new Date(d.month).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' }) : '-'}</td>
            <td data-label="Amount paid" class="font-bold text-success">₹${Number(d.amount).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
            <td data-label="Payment date" class="text-muted">${d.paid_at ? new Date(d.paid_at).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : formatDate(d.paid_at)}</td>
            <td data-label="Reference"><code class="text-xs font-semibold" style="color: var(--brand-secondary);">${d.payment_ref || '-'}</code></td>
            <td data-label="Status"><span class="badge bg-success-light text-success" style="padding: 6px 12px; font-weight: 600;">Paid</span></td>
            <td data-label="Receipt" class="pe-4 text-end">${downloadBtn}</td>
          </tr>
        `;
      }).join('');
    }
  }
  
  log('DUES', 'Dues tables rendered');
}

async function downloadInvoice(invoiceId, invoiceNumber) {
  try {
    showToast('Preparing download...', 'info');
    const response = await api.get(`/finance/invoices/${invoiceId}/download/`);
    if (!response.ok) {
      throw new Error('Could not download receipt');
    }
    const blob = await response.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Invoice_${invoiceNumber}.pdf`;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    a.remove();
    showToast('Invoice downloaded successfully', 'success');
  } catch (e) {
    console.error('Download Error:', e);
    showToast('Failed to download invoice receipt', 'error');
  }
}
window.downloadInvoice = downloadInvoice;

// ============================================
// Load Notices
// ============================================
async function loadNotices() {
  log('NOTICES', 'Loading notices...');
  
  let notices = [];
  try {
    const res = await api.get('/notices/');
    const data = await res.json();
    if (res.ok && data.results) {
      notices = data.results;
    }
    log('NOTICES', 'Notices loaded:', notices.length);
  } catch (e) {
    console.error('NOTICES', 'Error:', e);
  }
  
  const container = document.getElementById('notices-list');
  if (!container) {
    log('NOTICES', 'Container not found');
    return;
  }
  
  if (notices.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <i class="fas fa-bullhorn empty-state-icon"></i>
        <h4>No Notices</h4>
        <p>No notices posted yet</p>
      </div>
    `;
    return;
  }
  
  const pinned = notices.filter(n => n.is_pinned);
  const others = notices.filter(n => !n.is_pinned);
  
  let html = '';
  if (pinned.length) {
    html += '<h6 class="text-muted mb-3"><i class="fas fa-thumbtack me-1"></i> Pinned</h6>';
    html += pinned.map(n => `
      <div class="card mb-3 pinned-notice">
        <div class="card-body">
          <h6>${n.title || 'Notice'}</h6>
          <p class="mb-2">${n.body || ''}</p>
          <small class="text-muted">${formatDate(n.created_at)}</small>
        </div>
      </div>
    `).join('');
  }
  
  html += others.map(n => `
    <div class="card mb-3">
      <div class="card-body">
        <h6>${n.title || 'Notice'}</h6>
        <p class="mb-2">${n.body || ''}</p>
        <small class="text-muted">${formatDate(n.created_at)}</small>
      </div>
    </div>
  `).join('');
  
  container.innerHTML = html;
  log('NOTICES', 'Notices rendered');
}

// ============================================
// Edit/Delete Complaint
// ============================================
async function openEditComplaint(complaintId) {
  log('EDIT', 'Opening edit for complaint:', complaintId);
  
  try {
    const res = await api.get(`/complaints/${complaintId}/`);
    const complaint = await res.json();
    log('EDIT', 'Complaint data:', complaint);
    
    if (complaint.status !== 'open' && complaint.status !== 'in_progress') {
      showToast('Cannot edit complaints that are not open or in progress', 'error');
      return;
    }
    
    document.getElementById('edit-complaint-id').value = complaint.id;
    document.getElementById('edit-complaint-title').value = complaint.title || '';
    document.getElementById('edit-complaint-category').value = complaint.category || 'other';
    document.getElementById('edit-complaint-priority').value = complaint.priority || 'medium';
    document.getElementById('edit-complaint-desc').value = complaint.description || '';
    
    const modal = document.getElementById('complaintEditModal');
    if (modal) {
      new bootstrap.Modal(modal).show();
    }
  } catch (e) {
    console.error('EDIT', 'Error:', e);
    showToast('Error loading complaint details', 'error');
  }
}

document.getElementById('save-complaint-btn')?.addEventListener('click', async () => {
  const id = document.getElementById('edit-complaint-id').value;
  const data = {
    title: document.getElementById('edit-complaint-title').value,
    category: document.getElementById('edit-complaint-category').value,
    priority: document.getElementById('edit-complaint-priority').value,
    description: document.getElementById('edit-complaint-desc').value
  };
  
  if (!data.title.trim()) {
    showToast('Title is required', 'error');
    return;
  }
  
  const btn = document.getElementById('save-complaint-btn');
  setButtonLoading(btn, true);
  
  try {
    const res = await api.put(`/complaints/${id}/`, data);
    const result = await res.json();
    log('EDIT', 'Save response:', result);
    
    if (result.success) {
      showToast('Complaint updated!', 'success');
      const modal = document.getElementById('complaintEditModal');
      if (modal) bootstrap.Modal.getInstance(modal).hide();
      await Promise.all([loadMyComplaints(), loadDashboard()]);
    } else {
      showToast(result.message || 'Failed to update', 'error');
    }
  } catch (e) {
    showToast('Failed to update complaint', 'error');
  }
  
  setButtonLoading(btn, false);
});

document.getElementById('delete-complaint-btn')?.addEventListener('click', async () => {
  const id = document.getElementById('edit-complaint-id').value;
  
  if (!confirm('Are you sure you want to delete this complaint? This cannot be undone.')) {
    return;
  }
  
  const btn = document.getElementById('delete-complaint-btn');
  setButtonLoading(btn, true);
  
  try {
    const res = await api.delete(`/complaints/${id}/`);
    const result = await res.json();
    log('DELETE', 'Response:', result);
    
    if (result.success) {
      showToast('Complaint deleted!', 'success');
      const modal = document.getElementById('complaintEditModal');
      if (modal) bootstrap.Modal.getInstance(modal).hide();
      await Promise.all([loadMyComplaints(), loadDashboard()]);
    } else {
      showToast(result.message || 'Failed to delete', 'error');
    }
  } catch (e) {
    showToast('Failed to delete complaint', 'error');
  }
  
  setButtonLoading(btn, false);
});

async function deleteComplaint(complaintId) {
  if (!confirm('Are you sure you want to delete this complaint? This cannot be undone.')) {
    return;
  }
  
  try {
    const res = await api.delete(`/complaints/${complaintId}/`);
    const result = await res.json();
    
    if (result.success) {
      showToast('Complaint deleted!', 'success');
      await Promise.all([loadMyComplaints(), loadDashboard()]);
    } else {
      showToast(result.message || 'Failed to delete', 'error');
    }
  } catch (e) {
    showToast('Failed to delete complaint', 'error');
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
// Export Functions to Window
// ============================================
window.switchTab = switchTab;
window.loadProfile = loadProfile;
window.loadDashboard = loadDashboard;
window.loadMyComplaints = loadMyComplaints;
window.filterComplaints = filterComplaints;
window.loadServices = loadServices;
window.loadMyDues = loadMyDues;
window.loadNotices = loadNotices;
window.openBookingModal = openBookingModal;
window.cancelBooking = cancelBooking;
window.selectPriority = selectPriority;
window.openEditComplaint = openEditComplaint;
window.deleteComplaint = deleteComplaint;
window.editProfile = editProfile;

// ============================================
// Profile Management
// ============================================
async function loadProfile() {
  log('PROFILE', 'Loading profile...');
  
  try {
    // Fetch fresh profile data from API
    log('PROFILE', 'Calling /auth/me/ API...');
    const res = await api.get('/auth/me/');
    log('PROFILE', 'API Response status:', res.status);
    const result = await res.json();
    log('PROFILE', 'API Response data:', result);
    
    let user = null;
    
    if (res.ok && result.success) {
      user = result.data;
      log('PROFILE', 'Got user from API:', user);
      // Update localStorage with fresh data
      localStorage.setItem('panchayat_user', JSON.stringify(user));
    } else {
      // Fallback to cached data
      log('PROFILE', 'API failed, using cached data');
      user = auth.getUser();
    }
    
    if (!user) {
      log('PROFILE', 'No user found');
      return;
    }
    
    log('PROFILE', 'User data:', user);
    
    // Get DOM elements
    const nameEl = document.getElementById('profile-name');
    const emailEl = document.getElementById('profile-email');
    const phoneEl = document.getElementById('profile-phone');
    const roleEl = document.getElementById('profile-role');
    const flatEl = document.getElementById('profile-flat');
    const wingEl = document.getElementById('profile-wing');
    const userAvatar = document.getElementById('profile-avatar');
    const roleBadge = document.getElementById('profile-role-badge');
    
    log('PROFILE', 'DOM Elements found:', {
      nameEl: !!nameEl,
      emailEl: !!emailEl,
      phoneEl: !!phoneEl,
      roleEl: !!roleEl,
      flatEl: !!flatEl,
      wingEl: !!wingEl,
      userAvatar: !!userAvatar,
      roleBadge: !!roleBadge
    });
    
    // Format full name
    const nameValue = user.full_name || [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || user.email || 'User';
    
    // Get avatar initial
    const avatarInitial = (user.full_name || user.first_name || user.last_name || user.username || user.email || 'U')[0].toUpperCase();
    
    // Format role for display
    const roleDisplay = user.role ? user.role.charAt(0).toUpperCase() + user.role.slice(1) : 'User';
    
    // Update DOM elements
    if (nameEl) nameEl.textContent = nameValue;
    if (emailEl) emailEl.textContent = user.email || 'N/A';
    if (phoneEl) phoneEl.textContent = user.phone || 'N/A';
    if (roleEl) roleEl.textContent = roleDisplay;
    if (flatEl) flatEl.textContent = user.flat_no || 'N/A';
    if (wingEl) wingEl.textContent = user.wing || 'N/A';
    if (userAvatar) userAvatar.textContent = avatarInitial;
    if (roleBadge) roleBadge.textContent = roleDisplay;
    
    log('PROFILE', 'Profile loaded successfully');
  } catch (e) {
    console.error('PROFILE', 'Error loading profile:', e);
    // Fallback to cached data
    const user = auth.getUser();
    log('PROFILE', 'Fallback user:', user);
    if (user) {
      const nameEl = document.getElementById('profile-name');
      const emailEl = document.getElementById('profile-email');
      const phoneEl = document.getElementById('profile-phone');
      const userAvatar = document.getElementById('profile-avatar');
      
      const nameValue = user.full_name || [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || user.email || 'User';
      const avatarInitial = (user.full_name || user.first_name || user.last_name || user.username || user.email || 'U')[0].toUpperCase();
      
      if (nameEl) nameEl.textContent = nameValue;
      if (emailEl) emailEl.textContent = user.email || 'N/A';
      if (phoneEl) phoneEl.textContent = user.phone || 'N/A';
      if (userAvatar) userAvatar.textContent = avatarInitial;
    }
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
document.addEventListener('DOMContentLoaded', () => {
  // Override switchTab to load profile when profile tab is activated
  const originalSwitchTab = window.switchTab;
  window.switchTab = function(tabId) {
    originalSwitchTab(tabId);
    if (tabId === 'profile') {
      loadProfile();
    }
    if (tabId === 'chat') {
      if (typeof initChat === 'function') {
        initChat();
      }
    }
    if (tabId === 'visitors') {
      loadResidentVisitors();
    }
    if (tabId === 'polls') {
      loadResidentPolls();
    }
    // Stop chat polling when leaving chat tab
    if (tabId !== 'chat' && typeof stopPolling === 'function') {
      stopPolling();
    }
  };

  // If profile tab is already active on initial load, refresh it immediately
  const activeTabLink = document.querySelector('.sidebar .nav-link.active');
  const activeTab = activeTabLink?.dataset?.tab || (document.getElementById('tab-profile')?.classList.contains('active') ? 'profile' : (document.getElementById('tab-chat')?.classList.contains('active') ? 'chat' : null));
  if (activeTab === 'profile') {
    loadProfile();
  }
  if (activeTab === 'chat' && typeof initChat === 'function') {
    initChat();
  }

  // Pre-approve guest form handler
  const preForm = document.getElementById('pre-approve-form');
  if (preForm) {
    preForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      
      const submitBtn = document.getElementById('generate-passcard-btn');
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span> Generating...';
      }

      const payload = {
        name: document.getElementById('pre-guest-name').value.trim(),
        phone: document.getElementById('pre-guest-phone').value.trim(),
        purpose: document.getElementById('pre-guest-purpose').value
      };

      try {
        const response = await api.post('/visitors/', payload);
        const result = await response.json();

        if (result.success) {
          showToast('Pre-approved visitor passcard created!', 'success');
          
          document.getElementById('passcode-badge').textContent = result.data.passcode;
          document.getElementById('passcard-name').textContent = result.data.name;
          document.getElementById('passcard-code').textContent = result.data.passcode;

          document.getElementById('generated-passcard').classList.remove('d-none');
          preForm.reset();
          loadResidentVisitors();
        } else {
          showToast(result.message || 'Failed to generate passcard.', 'danger');
        }
      } catch (err) {
        console.error('Error generating pre-approval:', err);
        showToast('Connection error.', 'danger');
      }

      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<i class="fas fa-key me-2"></i>Generate Entry Pass';
      }
    });
  }

  // Approve/Deny buttons
  document.getElementById('btn-approve-visitor')?.addEventListener('click', () => respondToVisitor('approve'));
  document.getElementById('btn-deny-visitor')?.addEventListener('click', () => respondToVisitor('deny'));

  // Start real-time visitor alerts check
  checkPendingApprovalAlerts();
  setInterval(checkPendingApprovalAlerts, 5000);
});

// Visitor Management logic
let activeVisitorAlertId = null;

async function loadResidentVisitors() {
  const tbody = document.getElementById('resident-visitors-tbody');
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="4" class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm text-secondary"></div></td></tr>';

  try {
    const res = await api.get('/visitors/');
    const result = await res.json();
    if (result.success && result.data) {
      const visitors = result.data;
      if (visitors.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-4">No visitors logged yet.</td></tr>';
        return;
      }

      tbody.innerHTML = visitors.map(v => {
        let badgeClass = 'secondary';
        let statusText = v.status;
        if (v.status === 'pending') { badgeClass = 'warning'; statusText = 'Awaiting Approval'; }
        else if (v.status === 'approved') { badgeClass = 'success'; statusText = 'Approved'; }
        else if (v.status === 'denied') { badgeClass = 'danger'; statusText = 'Denied'; }
        else if (v.status === 'entered') { badgeClass = 'info'; statusText = 'Inside'; }
        else if (v.status === 'exited') { badgeClass = 'secondary'; statusText = 'Exited'; }

        let timeStr = '-';
        if (v.is_pre_approved && v.passcode) {
          timeStr = `<span class="badge bg-success font-monospace">Code: ${v.passcode}</span>`;
        } else if (v.entry_time) {
          timeStr = new Date(v.entry_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        } else {
          timeStr = new Date(v.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        }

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
            <td data-label="Purpose">${v.purpose}</td>
            <td data-label="Status"><span class="badge bg-${badgeClass}">${statusText}</span></td>
            <td data-label="Time / passcode">${timeStr}</td>
          </tr>
        `;
      }).join('');
    } else {
      tbody.innerHTML = '<tr><td colspan="4" class="text-center text-danger py-4">Failed to load logs.</td></tr>';
    }
  } catch (err) {
    console.error('Error loading resident visitors:', err);
    tbody.innerHTML = '<tr><td colspan="4" class="text-center text-danger py-4">Connection error.</td></tr>';
  }
}

async function checkPendingApprovalAlerts() {
  try {
    const res = await api.get('/visitors/');
    const result = await res.json();
    if (result.success && result.data) {
      // Find the first pending visitor request
      const pendingVisitor = result.data.find(v => v.status === 'pending');
      const alertCard = document.getElementById('pending-visitor-alert-card');

      if (pendingVisitor) {
        activeVisitorAlertId = pendingVisitor.id;
        const nameEl = document.getElementById('alert-guest-name');
        const purposeEl = document.getElementById('alert-guest-purpose');
        const photoContainer = document.getElementById('alert-guest-photo-container');
        if (nameEl) nameEl.textContent = pendingVisitor.name;
        if (purposeEl) purposeEl.textContent = pendingVisitor.purpose;
        if (photoContainer) {
          photoContainer.innerHTML = pendingVisitor.photo ?
            `<img src="${pendingVisitor.photo}" class="visitor-photo-thumbnail" onclick="showPhotoModal('${pendingVisitor.photo}', '${pendingVisitor.name.replace(/'/g, "\\'")}')" style="width: 48px; height: 48px;" title="Click to view full photo">` :
            `<div class="visitor-photo-placeholder" style="width: 48px; height: 48px; font-size: 1.1rem;"><i class="fas fa-user text-muted"></i></div>`;
        }
        if (alertCard) alertCard.classList.remove('d-none');
      } else {
        activeVisitorAlertId = null;
        if (alertCard) alertCard.classList.add('d-none');
      }
    }
  } catch (err) {
    console.error('Error checking pending visitor approvals:', err);
  }
}

async function respondToVisitor(action) {
  if (!activeVisitorAlertId) return;

  try {
    const res = await api.post(`/visitors/${activeVisitorAlertId}/approve/`, { action });
    const result = await res.json();
    if (result.success) {
      showToast(`Visitor request ${action}ed successfully!`, 'success');
      activeVisitorAlertId = null;
      const alertCard = document.getElementById('pending-visitor-alert-card');
      if (alertCard) alertCard.classList.add('d-none');
      loadResidentVisitors();
    } else {
      showToast(result.message || 'Failed to update visitor request.', 'danger');
    }
  } catch (err) {
    console.error('Error responding to visitor:', err);
    showToast('Connection error. Failed to respond to gate.', 'danger');
  }
}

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

// Make globally available
window.showPhotoModal = showPhotoModal;
window.showComplaintPhotoModal = showComplaintPhotoModal;
window.loadResidentVisitors = loadResidentVisitors;
window.respondToVisitor = respondToVisitor;
window.checkPendingApprovalAlerts = checkPendingApprovalAlerts;

// ============================================
// Emergency Alert System Integration
// ============================================
let emergencySocket = null;
let activeAlertTimer = null;
let currentEmergencyAlertId = null;

let invalidateAlertSnapshot = () => {};
function connectEmergencyWebSocket() {
  const token = localStorage.getItem('panchayat_token');
  if (!token) return;

  const loc = window.location;
  const wsStart = loc.protocol === 'https:' ? 'wss://' : 'ws://';
  const wsUrl = `${wsStart}${loc.host}/ws/alerts/?token=${token}`;

  log('EMERGENCY-WS', 'Connecting to:', wsUrl);
  emergencySocket = new WebSocket(wsUrl);

  emergencySocket.onmessage = function(e) {
    try {
      const data = JSON.parse(e.data);
      log('EMERGENCY-WS', 'Received event:', data);

      invalidateAlertSnapshot();
      if (data.type === 'initial_alerts') {
        renderEmergencyLogs(data.alerts);
        // Check if there is an active alert by the current user
        const currentUser = auth.getUser();
        if (currentUser) {
          const activeByMe = data.alerts.find(a => a.status === 'active' && String(a.user) === String(currentUser.id));
          if (activeByMe) {
            showActiveAlertState(activeByMe);
          }
        }
      } else if (data.action === 'triggered') {
        fetchActiveEmergencies();
        showEmergencyNotification(data.alert);
      } else if (data.action === 'cancelled' || data.action === 'resolved') {
        fetchActiveEmergencies();
        if (data.alert.id === currentEmergencyAlertId) {
          resetEmergencyUI();
        }
        showEmergencyToast(data.alert, data.action);
      }
    } catch(err) {
      console.error('[EMERGENCY-WS] Message parsing error:', err);
    }
  };

  emergencySocket.onclose = function(e) {
    log('EMERGENCY-WS', 'Connection closed. Reconnecting in 5s...', e);
    setTimeout(connectEmergencyWebSocket, 5000);
  };

  emergencySocket.onerror = function(err) {
    console.error('[EMERGENCY-WS] WebSocket error:', err);
  };
}

async function fetchActiveEmergencies() {
  try {
    const res = await api.get('/alerts/');
    const result = await res.json();
    if (result.success) {
      renderEmergencyLogs(result.data);
    }
  } catch (err) {
    console.error('[EMERGENCY] Error fetching alerts:', err);
  }
}

function renderEmergencyLogs(alerts) {
  const logContainer = document.getElementById('resident-emergency-logs');
  if (!logContainer) return;

  if (alerts.length === 0) {
    logContainer.innerHTML = `
      <div class="text-center py-4 text-muted">
        <i class="fas fa-shield-alt fs-3 mb-2 text-secondary"></i>
        <p class="mb-0">No active emergencies in your society.</p>
      </div>
    `;
    return;
  }

  let html = '';
  alerts.forEach(a => {
    let alertClass = 'list-group-item-light';
    let icon = '🚨';
    if (a.alert_type === 'fire') {
      alertClass = 'list-group-item-danger';
      icon = '🔥';
    } else if (a.alert_type === 'medical') {
      alertClass = 'list-group-item-warning text-dark';
      icon = '🚑';
    } else if (a.alert_type === 'theft') {
      alertClass = 'list-group-item-warning text-dark';
      icon = '🚨';
    }

    const createdTime = new Date(a.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    
    html += `
      <div class="list-group-item ${alertClass} d-flex align-items-center justify-content-between p-3 border-bottom border-danger-subtle">
        <div>
          <h6 class="mb-1 fw-bold">${icon} ${a.alert_type_display.toUpperCase()} EMERGENCY</h6>
          <p class="mb-0 small opacity-90"><i class="fas fa-map-marker-alt me-1"></i> Location: <strong>${a.location}</strong> &nbsp;|&nbsp; Triggered by: ${a.user_name}</p>
        </div>
        <div class="text-end">
          <span class="badge bg-danger mb-1">ACTIVE</span>
          <div class="text-small opacity-75">${createdTime}</div>
        </div>
      </div>
    `;
  });

  logContainer.innerHTML = html;
}

async function triggerEmergency(alertType) {
  const cooldownMsg = document.getElementById('alert-cooldown-message');
  if (cooldownMsg) cooldownMsg.classList.add('d-none');

  try {
    const res = await api.post('/alerts/', { alert_type: alertType });
    const result = await res.json();

    if (result.success) {
      invalidateAlertSnapshot();
      alertFeedback(result, `${alertType.toUpperCase()} Emergency Alert triggered successfully!`);
      showActiveAlertState(result.data);
    } else {
      if (result.non_field_errors || result.message) {
        const errorMsg = result.non_field_errors ? result.non_field_errors[0] : result.message;
        showToast(errorMsg, 'danger');
        if (cooldownMsg && (errorMsg.includes("cooldown") || errorMsg.includes("recently"))) {
          cooldownMsg.classList.remove('d-none');
          setTimeout(() => cooldownMsg.classList.add('d-none'), 5000);
        }
      } else {
        showToast('Failed to trigger emergency alert.', 'danger');
      }
    }
  } catch (err) {
    console.error('Trigger emergency error:', err);
    showToast('Network error triggering alert.', 'danger');
  }
}

function showActiveAlertState(alert) {
  currentEmergencyAlertId = alert.id;
  
  const triggerBtns = document.getElementById('emergency-trigger-buttons');
  if (triggerBtns) triggerBtns.classList.add('d-none');
  
  const activePanel = document.getElementById('active-alert-status');
  if (activePanel) activePanel.classList.remove('d-none');
  
  const typeSpan = document.getElementById('active-alert-type');
  if (typeSpan) typeSpan.textContent = alert.alert_type_display.toUpperCase();
  
  const locStrong = document.getElementById('active-alert-location');
  if (locStrong) locStrong.textContent = alert.location;

  // Start 10-second countdown for cancel
  startCancelCountdown(alert);
}

function startCancelCountdown(alert) {
  if (activeAlertTimer) clearInterval(activeAlertTimer);
  
  const timerContainer = document.getElementById('cancel-timer-container');
  const expiredContainer = document.getElementById('cancel-expired-message');
  const secondsSpan = document.getElementById('cancel-seconds');
  const progressBar = document.getElementById('cancel-progress');

  if (timerContainer) timerContainer.classList.remove('d-none');
  if (expiredContainer) expiredContainer.classList.add('d-none');

  const createdTime = new Date(alert.created_at).getTime();
  
  activeAlertTimer = setInterval(() => {
    const now = new Date().getTime();
    const elapsedSeconds = (now - createdTime) / 1000;
    const remainingSeconds = Math.max(0, 10 - elapsedSeconds);
    
    if (secondsSpan) secondsSpan.textContent = Math.ceil(remainingSeconds);
    if (progressBar) progressBar.style.width = `${(remainingSeconds / 10) * 100}%`;

    if (remainingSeconds <= 0) {
      clearInterval(activeAlertTimer);
      if (timerContainer) timerContainer.classList.add('d-none');
      if (expiredContainer) expiredContainer.classList.remove('d-none');
    }
  }, 100);
}

async function cancelEmergency() {
  if (!currentEmergencyAlertId) return;

  try {
    const res = await api.post(`/alerts/${currentEmergencyAlertId}/cancel/`, {});
    const result = await res.json();
    if (result.success) {
      invalidateAlertSnapshot();
      alertFeedback(result, 'Emergency alert cancelled (marked resolved).');
      resetEmergencyUI();
    } else {
      showToast(result.message || 'Failed to cancel emergency.', 'danger');
    }
  } catch (err) {
    console.error('Cancel emergency error:', err);
    showToast('Network error canceling alert.', 'danger');
  }
}

function resetEmergencyUI() {
  if (activeAlertTimer) {
    clearInterval(activeAlertTimer);
    activeAlertTimer = null;
  }
  currentEmergencyAlertId = null;

  const triggerBtns = document.getElementById('emergency-trigger-buttons');
  if (triggerBtns) triggerBtns.classList.remove('d-none');
  
  const activePanel = document.getElementById('active-alert-status');
  if (activePanel) activePanel.classList.add('d-none');
}

function loadEmergencyTab() {
  fetchActiveEmergencies();
}

function showEmergencyNotification(alert) {
  if (alert.alert_type === 'fire') {
    playBeepSound(660, 0.15, 3);
  }
  showToast(`🚨 Active Emergency: ${alert.alert_type_display.toUpperCase()} at ${alert.location}`, 'danger');
}

function showEmergencyToast(alert, action) {
  showToast(`Emergency alert at ${alert.location} has been marked ${action}.`, 'info');
}

function playBeepSound(frequency = 440, duration = 0.1, count = 1) {
  try {
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    let currentDelay = 0;
    for (let i = 0; i < count; i++) {
      setTimeout(() => {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.frequency.value = frequency;
        gain.gain.setValueAtTime(0.3, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + duration);
        osc.start(audioCtx.currentTime);
        osc.stop(audioCtx.currentTime + duration);
      }, currentDelay * 1000);
      currentDelay += (duration + 0.1);
    }
  } catch(e) {
    console.warn('Audio Context blocked or unsupported:', e);
  }
}

window.triggerEmergency = triggerEmergency;
window.cancelEmergency = cancelEmergency;
window.loadEmergencyTab = loadEmergencyTab;

// ============================================
// Polls & Voting System (Resident Logic)
// ============================================
let currentResidentPollsFilter = 'active';

function switchResidentPollsFilter(filter) {
  currentResidentPollsFilter = filter;
  const activeBtn = document.getElementById('btn-resident-polls-active');
  const expiredBtn = document.getElementById('btn-resident-polls-expired');
  if (filter === 'active') {
    if (activeBtn) activeBtn.className = 'btn btn-sm btn-primary px-3 rounded-pill';
    if (expiredBtn) expiredBtn.className = 'btn btn-sm btn-outline-secondary px-3 rounded-pill';
  } else {
    if (activeBtn) activeBtn.className = 'btn btn-sm btn-outline-secondary px-3 rounded-pill';
    if (expiredBtn) expiredBtn.className = 'btn btn-sm btn-primary px-3 rounded-pill';
  }
  loadResidentPolls();
}

async function loadResidentPolls() {
  const container = document.getElementById('resident-polls-list');
  if (!container) return;
  container.innerHTML = '<div class="col-12 text-center py-5"><div class="spinner spinner-lg"></div><p class="mt-3 text-muted">Loading polls...</p></div>';

  try {
    const res = await api.get('/polls/');
    const data = await res.json();
    const polls = data.results || data || [];

    const filteredPolls = polls.filter(poll => {
      const isExpired = poll.is_expired;
      const hasVoted = poll.has_voted;
      if (currentResidentPollsFilter === 'active') {
        return !isExpired && !hasVoted;
      } else {
        return isExpired || hasVoted;
      }
    });

    if (filteredPolls.length === 0) {
      container.innerHTML = `
        <div class="col-12 text-center py-5">
          <div class="empty-state">
            <i class="fas fa-vote-yea empty-state-icon text-muted" style="font-size: 3rem; margin-bottom: 12px; display: block;"></i>
            <h5 class="mt-3 text-muted">No ${currentResidentPollsFilter === 'active' ? 'active' : 'expired or voted'} polls found</h5>
          </div>
        </div>
      `;
      return;
    }

    container.innerHTML = filteredPolls.map(poll => {
      const isExpired = poll.is_expired;
      const hasVoted = poll.has_voted;
      const totalVotes = poll.total_votes || 0;

      let cardBodyHtml = '';

      if (!hasVoted && !isExpired) {
        const optionsHtml = (poll.options || []).map(opt => `
          <div class="form-check p-2 mb-2 bg-light rounded border text-start" style="padding-left: 2.5rem; border-radius: 8px;">
            <input class="form-check-input" type="radio" name="poll-radio-${poll.id}" id="poll-opt-${opt.id}" value="${opt.id}">
            <label class="form-check-label fw-semibold text-secondary mb-0 w-100 cursor-pointer" for="poll-opt-${opt.id}">
              ${opt.text}
            </label>
          </div>
        `).join('');

        cardBodyHtml = `
          <div class="my-3">
            ${optionsHtml}
          </div>
          <button class="btn btn-primary rounded-pill w-100 py-2 mt-2 shadow-sm" onclick="submitResidentVote(${poll.id})">
            <i class="fas fa-paper-plane me-2"></i>Cast Vote
          </button>
        `;
      } else {
        const shouldShowResults = poll.show_results || isExpired;
        
        if (shouldShowResults) {
          const optionsHtml = (poll.options || []).map(opt => {
            const pct = opt.percentage || 0;
            const isUserChoice = opt.id === poll.voted_option_id;
            return `
              <div class="mb-3">
                <div class="d-flex justify-content-between align-items-center mb-1">
                  <span class="fw-semibold text-secondary small text-start">
                    ${opt.text} ${isUserChoice ? '<span class="badge bg-success text-white rounded-pill ms-1" style="font-size: 10px; padding: 2px 6px;"><i class="fas fa-check-circle me-1"></i>Your Vote</span>' : ''}
                  </span>
                  <span class="badge bg-light text-dark small border">${opt.vote_count} votes (${pct}%)</span>
                </div>
                <div class="progress" style="height: 10px; border-radius: 5px; background-color: #f1f5f9;">
                  <div class="progress-bar ${isUserChoice ? 'bg-success' : 'bg-primary'}" role="progressbar" style="width: ${pct}%; border-radius: 5px;" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"></div>
                </div>
              </div>
            `;
          }).join('');

          cardBodyHtml = `
            <div class="my-3 text-start">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="fw-bold text-dark small"><i class="fas fa-chart-pie me-1 text-primary"></i>Live Results</span>
                <span class="text-muted small">Total: <strong>${totalVotes} votes</strong></span>
              </div>
              ${optionsHtml}
            </div>
            ${hasVoted ? `
              <div class="alert alert-success py-2 rounded-pill small mt-3 text-center border-0" style="background-color: #e8f5e9; color: #2e7d32;">
                <i class="fas fa-check-circle me-1"></i>You voted on this poll.
              </div>
            ` : `
              <div class="alert alert-warning py-2 rounded-pill small mt-3 text-center border-0" style="background-color: #fff3e0; color: #e65100;">
                <i class="fas fa-exclamation-circle me-1"></i>This poll has expired.
              </div>
            `}
          `;
        } else {
          cardBodyHtml = `
            <div class="my-5 text-center">
              <i class="fas fa-lock text-muted mb-3" style="font-size: 2.5rem; display: block; margin: 0 auto;"></i>
              <h6 class="fw-bold text-dark">Results are locked</h6>
              <p class="text-muted small mb-0">Thank you for voting! Results will be visible after the poll expires on ${formatDate(poll.end_time)} at ${formatTime(poll.end_time)}.</p>
            </div>
          `;
        }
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
            </div>
            <div class="card-body pt-2 d-flex flex-column justify-content-between flex-grow-1">
              <div>
                <h5 class="card-title fw-bold text-dark mb-1 text-start">${poll.title}</h5>
                <p class="card-text text-muted small mb-3 text-start">${poll.description || 'No description provided.'}</p>
                
                <div class="bg-light p-2 rounded mb-3 text-start small" style="border-radius: 8px;">
                  <div><strong>Expires on:</strong> ${formatDate(poll.end_time)} at ${formatTime(poll.end_time)}</div>
                </div>

                ${cardBodyHtml}
              </div>
              
              <div class="mt-3 text-end text-muted small border-top pt-2">
                Created by: <strong>${poll.created_by_name || 'Committee'}</strong>
              </div>
            </div>
          </div>
        </div>
      `;
    }).join('');

  } catch (err) {
    console.error('Error loading resident polls:', err);
    container.innerHTML = '<div class="col-12 text-center py-5 text-danger"><i class="fas fa-exclamation-triangle me-2"></i>Failed to load polls.</div>';
  }
}

async function submitResidentVote(pollId) {
  const selectedRadio = document.querySelector(`input[name="poll-radio-${pollId}"]:checked`);
  if (!selectedRadio) {
    showToast('Please select an option to vote.', 'warning');
    return;
  }

  const optionId = selectedRadio.value;
  const btn = selectedRadio.closest('.card-body').querySelector('button');
  const originalHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner spinner-sm me-2"></span> Casting vote...';

  try {
    const res = await api.post(`/polls/${pollId}/vote/`, { option_id: optionId });
    const result = await res.json();
    if (result.success) {
      showToast('Your vote has been cast successfully!', 'success');
      loadResidentPolls();
    } else {
      showToast(result.message || 'Failed to submit vote.', 'error');
      btn.disabled = false;
      btn.innerHTML = originalHtml;
    }
  } catch (err) {
    console.error('Vote submission error:', err);
    showToast('Error casting vote. Please try again.', 'error');
    btn.disabled = false;
    btn.innerHTML = originalHtml;
  }
}

window.switchResidentPollsFilter = switchResidentPollsFilter;
window.loadResidentPolls = loadResidentPolls;
window.submitResidentVote = submitResidentVote;

log('MAIN', 'Resident.js loaded successfully with Emergency Alert System & Polls');
