// socket.js - SocketIO interactions for matchmaking and multiplayer

const socket = io();

// Matchmaking Queue
function joinMatchmaking() {
    document.getElementById('mm-status').innerText = "SEEKING TIMELINE REVERBERATIONS...";
    document.getElementById('join-mm-btn').style.display = 'none';
    document.getElementById('cancel-mm-btn').style.display = 'inline-block';
    socket.emit('join_matchmaking', {});
}

function cancelMatchmaking() {
    document.getElementById('mm-status').innerText = "TIMELINE ECHO DAMPENED.";
    document.getElementById('join-mm-btn').style.display = 'inline-block';
    document.getElementById('cancel-mm-btn').style.display = 'none';
    socket.emit('cancel_matchmaking', {});
}

// Handlers
socket.on('match_found', (data) => {
    document.getElementById('mm-status').innerText = "MATCH FOUND! SYNCING TIMELINES...";
    setTimeout(() => {
        window.location.href = data.url;
    }, 1500);
});

socket.on('game_invite', (data) => {
    // Shows user a floating banner / modal for invite
    showInviteNotification(data);
});

socket.on('invite_sent', (data) => {
    alert("Match invite sent. Loading lobby...");
    window.location.href = data.url;
});

function inviteFriend(friendId) {
    socket.emit('send_game_invite', { friend_id: friendId });
}

function showInviteNotification(data) {
    const banner = document.createElement('div');
    banner.className = 'glass-panel';
    banner.style.position = 'fixed';
    banner.style.bottom = '20px';
    banner.style.right = '20px';
    banner.style.zIndex = '9999';
    banner.style.border = '1px solid #ff007f';
    banner.style.boxShadow = '0 0 15px rgba(255, 0, 127, 0.4)';
    
    banner.innerHTML = `
        <h4 style="color: #ff007f;">TIMELINE DUEL DETECTED</h4>
        <p style="margin: 10px 0;">Commander <strong>${data.inviter}</strong> challenges you!</p>
        <div style="display: flex; gap: 10px; margin-top: 10px;">
            <form action="${data.join_url}" method="POST" style="margin: 0;">
                <button type="submit" class="btn btn-small">Accept</button>
            </form>
            <button class="btn btn-secondary btn-small" onclick="this.parentElement.parentElement.remove()">Decline</button>
        </div>
    `;
    document.body.appendChild(banner);
}
