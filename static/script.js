// =====================================================
// BANKING SYSTEM — Transaction Handler with Popup
// =====================================================

function showPopup(message, type) {
    // type: 'processing', 'waiting', 'success', 'error'
    let overlay = document.getElementById('transaction-overlay');
    let popup = document.getElementById('transaction-popup');
    let icon = document.getElementById('popup-icon');
    let text = document.getElementById('popup-text');
    let closeBtn = document.getElementById('popup-close');

    overlay.style.display = 'flex';
    text.textContent = message;
    closeBtn.style.display = 'none';

    // Remove all previous classes
    popup.className = 'popup-box';

    if (type === 'processing') {
        popup.classList.add('popup-processing');
        icon.innerHTML = '<div class="spinner"></div>';
    } else if (type === 'waiting') {
        popup.classList.add('popup-waiting');
        icon.innerHTML = '<div class="spinner"></div>';
    } else if (type === 'success') {
        popup.classList.add('popup-success');
        icon.innerHTML = '✅';
        closeBtn.style.display = 'inline-block';
    } else if (type === 'error') {
        popup.classList.add('popup-error');
        icon.innerHTML = '❌';
        closeBtn.style.display = 'inline-block';
    }
}

function closePopup() {
    document.getElementById('transaction-overlay').style.display = 'none';
    // Reload to refresh balance display
    window.location.reload();
}

function handleTransaction(event, formId, actionName) {
    event.preventDefault();

    let form = document.getElementById(formId);
    let formData = new FormData(form);

    // Show processing popup
    showPopup('Processing your ' + actionName + '...', 'processing');

    // After 1 second, change to "please wait" to show it's working
    let waitTimer = setTimeout(function() {
        showPopup('Another transaction may be in process. Please wait...', 'waiting');
    }, 2000);

    // Send form data via AJAX
    fetch(form.action, {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        clearTimeout(waitTimer);
        if (data.status === 'success') {
            showPopup(data.message, 'success');
        } else {
            showPopup(data.message, 'error');
        }
    })
    .catch(error => {
        clearTimeout(waitTimer);
        showPopup('Something went wrong. Please try again.', 'error');
    });
}