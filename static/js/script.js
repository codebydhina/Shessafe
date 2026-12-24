/* =========================================
   SheSafe - Global JavaScript Utilities
   ========================================= */

document.addEventListener('DOMContentLoaded', function () {
    // Sidebar mobile drawer toggle
    const menuBtn = document.getElementById('mobileMenuBtn');
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove('open');
        if (overlay) overlay.classList.remove('open');
    }

    if (menuBtn && sidebar && overlay) {
        menuBtn.addEventListener('click', function () {
            sidebar.classList.toggle('open');
            overlay.classList.toggle('open');
        });
        overlay.addEventListener('click', closeSidebar);
    }

    // Auto-hide flash alerts after 5 seconds
    document.querySelectorAll('.auto-dismiss').forEach(function (alert) {
        setTimeout(function () {
            alert.style.transition = 'opacity 0.4s ease';
            alert.style.opacity = '0';
            setTimeout(function () { alert.remove(); }, 400);
        }, 5000);
    });

    // Global Quick SOS Modal with 5-second accidental activation cancel
    const quickSosBtn = document.getElementById('quickSosBtn');
    const sosModal = document.getElementById('globalSosModal');
    const sosCountdownEl = document.getElementById('globalSosCountdown');
    const sosCancelBtn = document.getElementById('globalSosCancelBtn');
    const sosConfirmNowBtn = document.getElementById('globalSosNowBtn');
    const sosStatusMsg = document.getElementById('globalSosStatusMsg');

    let countdownTimer = null;
    let activeAlertId = null;

    function clearSosTimer() {
        if (countdownTimer) {
            clearInterval(countdownTimer);
            countdownTimer = null;
        }
    }

    function sendSosAlert() {
        clearSosTimer();
        if (sosStatusMsg) sosStatusMsg.textContent = 'Capturing location & dispatching SOS alert...';

        const dispatch = (lat, lon) => {
            fetch('/api/sos/trigger', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ latitude: lat, longitude: lon })
            })
            .then(r => r.json())
            .then(data => {
                activeAlertId = data.alert_id;
                if (sosCountdownEl) sosCountdownEl.textContent = 'SENT';
                if (sosStatusMsg) {
                    sosStatusMsg.innerHTML = `<strong>Alert Active!</strong> ${data.notes}. Call <strong>112</strong> if in immediate danger.`;
                }
                if (sosConfirmNowBtn) sosConfirmNowBtn.style.display = 'none';
            })
            .catch(() => {
                if (sosStatusMsg) sosStatusMsg.textContent = 'Could not reach server. Please call 112 immediately.';
            });
        };

        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                pos => dispatch(pos.coords.latitude, pos.coords.longitude),
                () => dispatch(null, null),
                { timeout: 4000 }
            );
        } else {
            dispatch(null, null);
        }
    }

    if (quickSosBtn && sosModal) {
        quickSosBtn.addEventListener('click', function () {
            activeAlertId = null;
            let seconds = 5;
            if (sosCountdownEl) sosCountdownEl.textContent = seconds;
            if (sosConfirmNowBtn) sosConfirmNowBtn.style.display = 'inline-flex';
            if (sosStatusMsg) sosStatusMsg.textContent = 'Sending SOS alert in 5 seconds. Cancel if triggered accidentally.';
            sosModal.classList.add('open');

            clearSosTimer();
            countdownTimer = setInterval(function () {
                seconds -= 1;
                if (sosCountdownEl) sosCountdownEl.textContent = seconds;
                if (seconds <= 0) {
                    sendSosAlert();
                }
            }, 1000);
        });
    }

    if (sosConfirmNowBtn) {
        sosConfirmNowBtn.addEventListener('click', sendSosAlert);
    }

    if (sosCancelBtn && sosModal) {
        sosCancelBtn.addEventListener('click', function () {
            clearSosTimer();
            if (activeAlertId) {
                fetch('/api/sos/cancel', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ alert_id: activeAlertId })
                }).catch(() => {});
            }
            sosModal.classList.remove('open');
        });
    }
});
