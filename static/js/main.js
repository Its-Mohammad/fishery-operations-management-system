// ===== FMS v3 - Enhanced JavaScript =====
document.addEventListener('DOMContentLoaded', function() {
    initSidebar();
    initTheme();
    initToasts();
    initAlerts();
    initAnimations();
    initKeyboardShortcuts();
    initFileDropZones();
    initTabs();
    initPrintButton();
});

if (document.querySelector('.notification-bell') || document.getElementById('notifBadge')) {
    initWebSocket();
}

// ===== Sidebar =====
function initSidebar() {
    const toggle = document.getElementById('sidebarToggle');
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    const mainContent = document.querySelector('.main-content');
    const collapseBtn = document.getElementById('sidebarCollapse');

    if (toggle) toggle.addEventListener('click', () => {
        sidebar.classList.toggle('show');
        if (overlay) overlay.classList.toggle('show');
    });
    if (overlay) overlay.addEventListener('click', () => {
        sidebar.classList.remove('show');
        overlay.classList.remove('show');
    });
    if (collapseBtn) collapseBtn.addEventListener('click', () => {
        sidebar.classList.toggle('collapsed');
        if (mainContent) mainContent.classList.toggle('expanded');
        fetch('/accounts/toggle-sidebar/', {method:'POST', headers:{'X-CSRFToken':getCSRF()}});
    });
}

// ===== Dark Mode =====
function initTheme() {
    const btn = document.getElementById('themeToggle');
    if (!btn) return;
    btn.addEventListener('click', () => {
        fetch('/accounts/toggle-theme/', {method:'POST', headers:{'X-CSRFToken':getCSRF()}})
        .then(r => r.json())
        .then(d => {
            document.documentElement.setAttribute('data-theme', d.theme);
            btn.innerHTML = d.theme === 'dark' ? '<i class="bi bi-sun"></i>' : '<i class="bi bi-moon"></i>';
            showToast('Theme', `Switched to ${d.theme} mode`, 'info');
        });
    });
}

// ===== Toast Notifications =====
function initToasts() {
    // Convert Django messages to toasts
    document.querySelectorAll('.alert-custom').forEach(alert => {
        const msg = alert.textContent.trim();
        const type = alert.classList.contains('alert-success') ? 'success' :
                     alert.classList.contains('alert-danger') || alert.classList.contains('alert-error') ? 'error' :
                     alert.classList.contains('alert-warning') ? 'warning' : 'info';
        showToast('', msg, type);
        alert.remove();
    });
}

function showToast(title, message, type='info', duration=5000) {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = `toast-item ${type}`;
    const icon = type === 'success' ? 'bi-check-circle-fill' :
                 type === 'error' ? 'bi-exclamation-triangle-fill' :
                 type === 'warning' ? 'bi-exclamation-circle-fill' : 'bi-info-circle-fill';
    toast.innerHTML = `
        <i class="bi ${icon}" style="font-size:18px;color:inherit;flex-shrink:0;margin-top:2px"></i>
        <div><div class="toast-title">${title}</div><div class="toast-msg">${message}</div></div>
        <span class="toast-close"><i class="bi bi-x"></i></span>`;
    container.appendChild(toast);
    toast.querySelector('.toast-close').addEventListener('click', () => removeToast(toast));
    setTimeout(() => removeToast(toast), duration);
}

function removeToast(el) {
    if (!el || !el.parentNode) return;
    el.style.animation = 'slideOut .3s ease forwards';
    setTimeout(() => el.remove(), 300);
}

// ===== Auto-dismiss alerts (fallback) =====
function initAlerts() {
    document.querySelectorAll('.alert-dismissible').forEach(a => {
        setTimeout(() => { try { a.remove(); } catch(e) {} }, 5000);
    });
}

// ===== Scroll Animations =====
function initAnimations() {
    const cards = document.querySelectorAll('.stat-card,.data-card,.form-card');
    const obs = new IntersectionObserver(entries => {
        entries.forEach(e => { if (e.isIntersecting) { e.target.style.opacity='1'; e.target.style.transform='translateY(0)'; }});
    }, {threshold:.1});
    cards.forEach(c => { c.style.opacity='0'; c.style.transform='translateY(15px)'; c.style.transition='opacity .5s,transform .5s'; obs.observe(c); });
}

// ===== Keyboard Shortcuts =====
function initKeyboardShortcuts() {
    document.addEventListener('keydown', e => {
        // Alt+D = Dashboard
        if (e.altKey && e.key === 'd') { e.preventDefault(); window.location.href = '/dashboard/'; }
        // Alt+N = New Farm
        if (e.altKey && e.key === 'n') { e.preventDefault(); window.location.href = '/farms/create/'; }
        // Alt+F = Farm List
        if (e.altKey && e.key === 'f') { e.preventDefault(); window.location.href = '/farms/'; }
        // Alt+R = Reports
        if (e.altKey && e.key === 'r') { e.preventDefault(); window.location.href = '/reports/summary/'; }
        // Alt+K = Show shortcuts
        if (e.altKey && e.key === 'k') { e.preventDefault(); showShortcutsModal(); }
        // Alt+P = Print
        if (e.altKey && e.key === 'p') { e.preventDefault(); window.print(); }
        // Escape = Close modals
        if (e.key === 'Escape') { document.querySelectorAll('.modal.show').forEach(m => { bootstrap.Modal.getInstance(m)?.hide(); }); }
    });
}

function showShortcutsModal() {
    const existing = document.getElementById('shortcutsModal');
    if (existing) { new bootstrap.Modal(existing).show(); return; }
    const modal = document.createElement('div');
    modal.id = 'shortcutsModal';
    modal.className = 'modal fade';
    modal.innerHTML = `<div class="modal-dialog"><div class="modal-content" style="background:var(--bg-card);color:var(--text-primary)">
        <div class="modal-header border-0"><h5 class="modal-title"><i class="bi bi-keyboard me-2"></i>Keyboard Shortcuts</h5><button type="button" class="btn-close" data-bs-dismiss="modal"></button></div>
        <div class="modal-body">
        <table class="table table-sm" style="color:var(--text-primary)">
        <tr><td><span class="kbd">Alt</span>+<span class="kbd">D</span></td><td>Dashboard</td></tr>
        <tr><td><span class="kbd">Alt</span>+<span class="kbd">N</span></td><td>New Farm</td></tr>
        <tr><td><span class="kbd">Alt</span>+<span class="kbd">F</span></td><td>Farm List</td></tr>
        <tr><td><span class="kbd">Alt</span>+<span class="kbd">R</span></td><td>Reports</td></tr>
        <tr><td><span class="kbd">Alt</span>+<span class="kbd">P</span></td><td>Print Page</td></tr>
        <tr><td><span class="kbd">Alt</span>+<span class="kbd">K</span></td><td>Show Shortcuts</td></tr>
        <tr><td><span class="kbd">Esc</span></td><td>Close Modals</td></tr>
        </table></div></div></div>`;
    document.body.appendChild(modal);
    new bootstrap.Modal(modal).show();
}

// ===== File Drag & Drop =====
function initFileDropZones() {
    document.querySelectorAll('input[type="file"]').forEach(input => {
        const wrapper = document.createElement('div');
        wrapper.className = 'file-drop-zone';
        wrapper.innerHTML = '<i class="bi bi-cloud-arrow-up d-block"></i><p>Drag & drop file here or click to browse</p><div class="file-name"></div>';
        input.style.display = 'none';
        input.parentNode.insertBefore(wrapper, input);
        wrapper.appendChild(input);

        wrapper.addEventListener('click', e => { if (e.target !== input) input.click(); });
        wrapper.addEventListener('dragover', e => { e.preventDefault(); wrapper.classList.add('dragover'); });
        wrapper.addEventListener('dragleave', () => wrapper.classList.remove('dragover'));
        wrapper.addEventListener('drop', e => {
            e.preventDefault();
            wrapper.classList.remove('dragover');
            if (e.dataTransfer.files.length) {
                input.files = e.dataTransfer.files;
                wrapper.querySelector('.file-name').textContent = e.dataTransfer.files[0].name;
            }
        });
        input.addEventListener('change', () => {
            if (input.files.length) wrapper.querySelector('.file-name').textContent = input.files[0].name;
        });
    });
}

// ===== WebSocket Notifications =====
function initWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/notifications/`;

    let ws = null;
    let reconnectInterval = 3000;
    let reconnectTimer = null;
    let manuallyClosed = false;

    function connect() {
        if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
            return;
        }

        try {
            ws = new WebSocket(wsUrl);

            ws.onopen = () => {
                console.log('WS connected');
                reconnectInterval = 3000;
            };

            ws.onmessage = (e) => {
                let data;

                try {
                    data = JSON.parse(e.data);
                } catch (err) {
                    console.error('Invalid WS message:', e.data);
                    return;
                }

                showToast(
                    data.title || 'Notification',
                    data.message || '',
                    data.type === 'action_required' ? 'warning' : 'info',
                    8000
                );

                updateNotificationBadge();

                const bell = document.querySelector('.notification-bell');
                if (bell) {
                    bell.classList.add('bell-ring');
                    setTimeout(() => bell.classList.remove('bell-ring'), 600);
                }
            };

            ws.onclose = (event) => {
                console.warn('WS closed:', event.code, event.reason);

                if (manuallyClosed) return;

                clearTimeout(reconnectTimer);

                reconnectTimer = setTimeout(() => {
                    connect();
                }, reconnectInterval);

                reconnectInterval = Math.min(reconnectInterval * 1.5, 30000);
            };

            ws.onerror = (error) => {
                console.error('WS error:', error);

                if (ws && ws.readyState !== WebSocket.CLOSED) {
                    ws.close();
                }
            };
        } catch (e) {
            console.error('WS connection failed:', e);

            clearTimeout(reconnectTimer);

            reconnectTimer = setTimeout(() => {
                connect();
            }, reconnectInterval);

            reconnectInterval = Math.min(reconnectInterval * 1.5, 30000);
        }
    }

    connect();

    setInterval(updateNotificationBadge, 30000);

    return function closeWebSocket() {
        manuallyClosed = true;
        clearTimeout(reconnectTimer);

        if (ws) {
            ws.close();
        }
    };
}

function updateNotificationBadge() {
    fetch('/notifications/count/')
    .then(r => r.json())
    .then(d => {
        const badge = document.getElementById('notifBadge');
        if (badge) {
            badge.textContent = d.count;
            badge.style.display = d.count > 0 ? 'inline-block' : 'none';
        }
    }).catch(() => {});
}

// ===== Tab Persistence =====
function initTabs() {
    const params = new URLSearchParams(window.location.search);
    const tab = params.get('tab');
    if (tab) {
        const el = document.querySelector(`[data-bs-target="#${tab}"]`);
        if (el) new bootstrap.Tab(el).show();
    }
    document.querySelectorAll('.farm-tabs .nav-link').forEach(link => {
        link.addEventListener('shown.bs.tab', e => {
            const url = new URL(window.location);
            url.searchParams.set('tab', e.target.getAttribute('data-bs-target').replace('#',''));
            window.history.replaceState({}, '', url);
        });
    });
}

// ===== Print =====
function initPrintButton() {
    const btn = document.getElementById('printBtn');
    if (btn) btn.addEventListener('click', () => window.print());
}

// ===== Map Initialization =====
function initMap(lat, lng, name) {
    const container = document.getElementById('farmMap');
    if (!container) return;
    if (!lat || !lng) {
        container.innerHTML = '<div class="map-fallback"><div class="coords"><i class="bi bi-geo-alt"></i><p>No coordinates available</p></div></div>';
        return;
    }
    try {
        const map = L.map('farmMap').setView([lat, lng], 13);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '© OpenStreetMap',
            maxZoom: 18,
        }).addTo(map);
        L.marker([lat, lng]).addTo(map).bindPopup(name || 'Farm Location').openPopup();
        // If tiles fail to load, show fallback
        setTimeout(() => {
            const tiles = container.querySelectorAll('.leaflet-tile-loaded');
            if (tiles.length === 0) {
                container.innerHTML = `<div class="map-fallback"><div class="coords"><i class="bi bi-geo-alt"></i><p><strong>Lat:</strong> ${lat}<br><strong>Lng:</strong> ${lng}</p><small class="text-muted">Map tiles unavailable (no internet)</small></div></div>`;
            }
        }, 5000);
    } catch(e) {
        container.innerHTML = `<div class="map-fallback"><div class="coords"><i class="bi bi-geo-alt"></i><p><strong>Lat:</strong> ${lat}<br><strong>Lng:</strong> ${lng}</p></div></div>`;
    }
}

// ===== Tour/Onboarding =====
function startTour() {
    if (typeof driver === 'undefined') return;
    const driverObj = driver.js.driver({
        showProgress: true,
        steps: [
            {element: '.sidebar-brand', popover: {title: 'Welcome to FMS!', description: 'Fishery Management System - manage farms from registration to completion.'}},
            {element: '.sidebar-menu', popover: {title: 'Navigation', description: 'Use the sidebar to navigate between different sections based on your role.'}},
            {element: '.stat-card', popover: {title: 'Statistics', description: 'Quick overview of system statistics.'}},
            {element: '#themeToggle', popover: {title: 'Dark Mode', description: 'Toggle between light and dark themes.'}},
            {element: '.notification-bell', popover: {title: 'Notifications', description: 'Real-time notifications for actions that need your attention.'}},
        ],
        onDestroyStarted: () => {
            fetch('/accounts/dismiss-tour/', {method:'POST', headers:{'X-CSRFToken':getCSRF()}});
            driverObj.destroy();
        }
    });
    driverObj.drive();
}

// ===== Confirm Action =====
function confirmAction(msg) { return confirm(msg || 'Are you sure?'); }

// ===== CSRF Token =====
function getCSRF() {
    const cookie = document.cookie.split(';').find(c => c.trim().startsWith('csrftoken='));
    return cookie ? cookie.split('=')[1] : '';
}
