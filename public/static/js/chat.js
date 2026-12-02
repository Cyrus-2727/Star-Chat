let socket = null;
let selectedUser = null;
let currentUserAvatar = null;
let currentTab = 'friends';
let allFriends = [];
let allUsers = [];
let displayedMessageIds = [];
let messageRequest = 0;
let sendingMessage = false;
const hosted = document.body.dataset.transport === 'poll';
const uploadLimit = Number(document.body.dataset.uploadLimit);

const emojiData = {
    smile: ['😀', '😃', '😄', '😁', '😆', '😅', '🤣', '😂', '🙂', '😊', '😇', '🥰', '😍', '🤩', '😘', '😗', '😚', '😙', '😋', '😛', '😜', '🤪', '😝', '🤑', '🤗', '🤭', '🤫', '🤔', '🤐', '🤨', '😐', '😑', '😶', '😏', '😒', '🙄', '😬', '🤥', '😌', '😔', '😪', '🤤', '😴', '😷', '🤒', '🤕', '🤢', '🤮', '🤧', '🥵', '🥶', '🥴', '😵', '🤯'],
    love: ['❤️', '🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '🤎', '💔', '❣️', '💕', '💞', '💓', '💗', '💖', '💘', '💝', '💟', '💋', '💌', '💍', '💎', '💏', '💑', '👩‍❤️‍👨', '👨‍❤️‍👨', '👩‍❤️‍💋‍👨', '👩‍❤️‍💋‍👩', '💑', '💏', '👪'],
    hand: ['👋', '🤚', '🖐️', '✋', '🖖', '👌', '🤌', '🤏', '✌️', '🤞', '🤟', '🤘', '🤙', '👈', '👉', '👆', '🖕', '👇', '☝️', '👍', '👎', '✊', '👊', '🤛', '🤜', '👏', '🙌', '👐', '🤲', '🤝', '🙏'],
    animal: ['🐱', '🐶', '🐭', '🐹', '🐰', '🦊', '🐻', '🐼', '🐨', '🐯', '🦁', '🐮', '🐷', '🐸', '🐵', '🐔', '🐧', '🐦', '🐤', '🦆', '🦅', '🦉', '🦇', '🐺', '🐗', '🐴', '🦄', '🐝', '🐛', '🦋', '🐌', '🐞', '🐜', '🦟', '🦗', '🕷️', '🦂', '🐢', '🐍', '🦎', '🦖', '🦕', '🐙', '🦑', '🦐', '🦞', '🦀', '🐡', '🐠', '🐟', '🐬', '🐳', '🐋', '🦈'],
    food: ['🍔', '🍕', '🍟', '🌭', '🍿', '🧂', '🥓', '🥚', '🍳', '🧇', '🥞', '🧈', '🍞', '🥐', '🥖', '🥨', '🧀', '🥗', '🥙', '🥪', '🌮', '🌯', '🫔', '🥫', '🍝', '🍜', '🍲', '🍛', '🍣', '🍱', '🥟', '🦪', '🍤', '🍙', '🍚', '🍘', '🍥', '🥠', '🥮', '🍢', '🍡', '🍧', '🍨', '🍦', '🥧', '🧁', '🍰', '🎂', '🍮', '🍭', '🍬', '🍫', '🍿', '🍩', '🍪', '🌰', '🥜', '🍯', '🥛', '🍼', '☕', '🫖', '🍵', '🧃', '🥤', '🍶', '🍺', '🍻', '🥂', '🍷', '🥃', '🍸', '🍹'],
    activity: ['⚽', '🏀', '🏈', '⚾', '🥎', '🎾', '🏐', '🏉', '🥏', '🎱', '🪀', '🏓', '🏸', '🏒', '🏑', '🥍', '🏏', '🪃', '🥅', '⛳', '🪁', '🏹', '🎣', '🤿', '🥊', '🥋', '🎽', '🛹', '🛼', '🛷', '⛸️', '🥌', '🎿', '⛷️', '🏂', '🪂', '🏋️', '🤼', '🤸', '🤺', '⛹️', '🤾', '🏌️', '🏇', '🧘']
};

document.addEventListener('DOMContentLoaded', () => {
    loadFriends();
    loadFriendRequestCount();
    loadCurrentUserAvatar();
    if (hosted) {
        scheduleRefresh();
    } else {
        initSocket();
    }

    const messageInput = document.getElementById('messageInput');
    const sendBtn = document.getElementById('sendBtn');
    const searchInput = document.getElementById('searchInput');
    const fileInput = document.getElementById('fileInput');
    const avatarInput = document.getElementById('avatarInput');
    const emojiBtn = document.getElementById('emojiBtn');
    const emojiPanel = document.getElementById('emojiPanel');

    sendBtn.addEventListener('click', sendMessage);
    messageInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendMessage();
        }
    });

    searchInput.addEventListener('input', handleSearch);

    fileInput.addEventListener('change', handleFileSelect);
    
    if (avatarInput) {
        avatarInput.addEventListener('change', handleAvatarSelect);
    }

    emojiBtn.addEventListener('click', toggleEmojiPanel);

    document.addEventListener('click', (e) => {
        if (!emojiPanel.contains(e.target) && e.target !== emojiBtn) {
            emojiPanel.style.display = 'none';
        }
    });

    initEmojiPanel();
});

function loadCurrentUserAvatar() {
    fetch('/api/avatar')
        .then(response => response.json())
        .then(data => {
            if (data.url) {
                currentUserAvatar = data.url;
                updateUserAvatarDisplay(data.url);
            }
        });
}

function updateUserAvatarDisplay(avatarUrl) {
    const userAvatar = document.getElementById('userAvatar');
    if (userAvatar && avatarUrl) {
        userAvatar.innerHTML = `<img src="${escapeHtml(avatarUrl)}" alt="头像">`;
    }
}

function handleAvatarSelect(e) {
    const file = e.target.files[0];
    if (!file) return;
    if (uploadLimit && file.size > uploadLimit) {
        alert('头像不能超过 4 MiB。');
        return;
    }

    const formData = new FormData();
    formData.append('avatar', file);

    fetch('/api/avatar', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.url) {
            currentUserAvatar = data.url;
            updateUserAvatarDisplay(data.url);
        }
    })
    .catch(error => {
        console.error('Avatar upload error:', error);
    });

    e.target.value = '';
}

function editNickname() {
    document.getElementById('currentNickname').style.display = 'none';
    document.querySelector('.edit-nickname').style.display = 'none';
    document.getElementById('nicknameInput').style.display = 'inline';
    document.getElementById('saveNicknameBtn').style.display = 'inline';
    document.getElementById('cancelNicknameBtn').style.display = 'inline';
    document.getElementById('nicknameInput').focus();
}

function cancelNicknameEdit() {
    document.getElementById('currentNickname').style.display = 'inline';
    document.querySelector('.edit-nickname').style.display = 'inline';
    document.getElementById('nicknameInput').style.display = 'none';
    document.getElementById('saveNicknameBtn').style.display = 'none';
    document.getElementById('cancelNicknameBtn').style.display = 'none';
    document.getElementById('nicknameInput').value = '';
}

function saveNickname() {
    const newNickname = document.getElementById('nicknameInput').value.trim();
    
    if (!newNickname) {
        alert('请输入昵称');
        return;
    }

    fetch('/api/user/nickname', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nickname: newNickname })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            document.getElementById('currentNickname').textContent = data.nickname;
            cancelNicknameEdit();
            loadFriends();
        } else {
            alert(data.error || '修改失败');
        }
    });
}

function initSocket() {
    socket = io();

    socket.on('connect', () => {
        socket.emit('join');
    });

    socket.on('receive_message', (message) => {
        if (selectedUser && message.sender_id === selectedUser.id) {
            loadMessages(selectedUser.id);
        }
    });

    socket.on('friend_request_notification', (data) => {
        console.log('Friend request received:', data);
        alert(`${data.sender_nickname} 发送了好友请求`);
        loadFriendRequestCount();
        if (currentTab === 'requests') {
            loadFriendRequests();
        }
    });

    socket.on('friend_request_response', (data) => {
        if (data.success) {
            alert('好友请求已发送');
        } else {
            alert(data.error || '发送失败');
        }
    });

    socket.on('friend_request_accepted', (data) => {
        alert(`${data.friend_nickname} 接受了你的好友请求`);
        loadFriends();
    });
}

async function scheduleRefresh() {
    let refreshNumber = 0;
    async function refresh() {
        if (!document.hidden) {
            const requests = [];
            if (selectedUser) requests.push(loadMessages(selectedUser.id));
            if (refreshNumber++ % 3 === 0) {
                requests.push(loadFriendRequestCount());
                if (currentTab === 'friends') requests.push(loadFriends());
                if (currentTab === 'requests') requests.push(loadFriendRequests());
            }
            await Promise.allSettled(requests);
        }
        setTimeout(refresh, 4000);
    }
    setTimeout(refresh, 4000);
}

async function postJson(url, data) {
    const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || '请求失败');
    return result;
}

function switchTab(tab) {
    currentTab = tab;
    
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelector(`.tab-btn[onclick="switchTab('${tab}')"]`).classList.add('active');
    
    document.getElementById('userList').style.display = 'none';
    document.getElementById('friendRequests').style.display = 'none';
    document.getElementById('searchResults').style.display = 'none';
    document.getElementById('searchBox').style.display = 'none';

    if (tab === 'friends') {
        document.getElementById('userList').style.display = 'block';
        loadFriends();
    } else if (tab === 'requests') {
        document.getElementById('friendRequests').style.display = 'block';
        loadFriendRequests();
    } else if (tab === 'search') {
        document.getElementById('searchBox').style.display = 'block';
        document.getElementById('searchResults').style.display = 'block';
        document.getElementById('searchInput').value = '';
        document.getElementById('searchEmpty').style.display = 'block';
    }
}

function loadFriends() {
    return fetch('/api/friends')
        .then(response => response.json())
        .then(friends => {
            allFriends = friends;
            renderUserList(friends);
        });
}

function loadFriendRequestCount() {
    return fetch('/api/friend-requests/count')
        .then(response => response.json())
        .then(data => {
            const requestsTab = document.querySelector('.tab-btn[onclick="switchTab(\'requests\')"]');
            if (requestsTab) {
                const existingBadge = requestsTab.querySelector('.badge');
                if (existingBadge) {
                    requestsTab.removeChild(existingBadge);
                }
                
                if (data.count > 0) {
                    const badge = document.createElement('span');
                    badge.className = 'badge';
                    badge.textContent = data.count;
                    requestsTab.appendChild(badge);
                }
            }
        });
}

function getLastMessage(friendId, callback) {
    fetch(`/api/messages/${friendId}`)
        .then(response => response.json())
        .then(messages => {
            if (messages.length > 0) {
                const lastMsg = messages[messages.length - 1];
                let preview = '';
                if (lastMsg.file_type === 'image') {
                    preview = '[图片]';
                } else if (lastMsg.file_type === 'video') {
                    preview = '[视频]';
                } else {
                    preview = lastMsg.content.substring(0, 20);
                    if (lastMsg.content.length > 20) {
                        preview += '...';
                    }
                }
                callback(preview, lastMsg.timestamp);
            } else {
                callback('', '');
            }
        })
        .catch(() => {
            callback('', '');
        });
}

function loadFriendRequests() {
    return fetch('/api/friend-requests')
        .then(response => response.json())
        .then(requests => {
            renderFriendRequests(requests);
        });
}

function handleSearch() {
    const query = document.getElementById('searchInput').value.trim();
    const resultsDiv = document.getElementById('searchResults');
    if (!query) {
        resultsDiv.innerHTML = '<div class="empty-state"><p>输入关键词搜索用户</p></div>';
        return;
    }
    
    fetch(`/api/search-users?q=${encodeURIComponent(query)}`)
        .then(response => response.json())
        .then(users => {
            renderSearchResults(users);
        });
}

function renderSearchResults(users) {
    const resultsDiv = document.getElementById('searchResults');
    resultsDiv.innerHTML = '';

    if (users.length === 0) {
        resultsDiv.innerHTML = '<div class="empty-state"><p>未找到匹配的用户</p></div>';
        return;
    }

    users.forEach(user => {
        const userItem = document.createElement('div');
        userItem.className = 'user-item';
        userItem.dataset.userId = user.id;
        
        const avatarHtml = user.avatar 
            ? `<div class="avatar"><img src="${escapeHtml(user.avatar)}" alt=""></div>`
            : `<div class="avatar">${escapeHtml(user.nickname ? user.nickname[0].toUpperCase() : '?')}</div>`;
        
        userItem.innerHTML = `
            ${avatarHtml}
            <div class="info">
                <div class="name">${escapeHtml(user.nickname)}</div>
                <div class="username">@${escapeHtml(user.username)}</div>
            </div>
            <button class="add-friend-btn" onclick="sendFriendRequest('${user.id}')">添加好友</button>
        `;
        resultsDiv.appendChild(userItem);
    });
}

async function sendFriendRequest(userId) {
    try {
        await postJson('/api/friend-requests', { receiver_id: userId });
        alert('好友请求已发送');
    } catch (error) {
        alert(error.message || '发送失败');
    }
}

function renderFriendRequests(requests) {
    const requestsDiv = document.getElementById('friendRequests');
    if (requests.length === 0) {
        requestsDiv.innerHTML = '<div class="empty-state" id="requestsEmpty"><p>暂无好友请求</p></div>';
        return;
    }
    requestsDiv.innerHTML = '';

    requests.forEach(req => {
        const requestItem = document.createElement('div');
        requestItem.className = 'friend-request-item';
        requestItem.dataset.requestId = req.id;
        
        const avatarHtml = req.sender_avatar 
            ? `<div class="avatar"><img src="${escapeHtml(req.sender_avatar)}" alt=""></div>`
            : `<div class="avatar">${escapeHtml(req.sender_nickname ? req.sender_nickname[0].toUpperCase() : '?')}</div>`;
        
        requestItem.innerHTML = `
            ${avatarHtml}
            <div class="request-info">
                <div class="name">${escapeHtml(req.sender_nickname)}</div>
                <div class="time">${formatTime(req.created_at)}</div>
            </div>
            <div class="request-actions">
                <button class="accept-btn" onclick="acceptFriendRequest('${req.id}')">接受</button>
                <button class="reject-btn" onclick="rejectFriendRequest('${req.id}')">拒绝</button>
            </div>
        `;
        requestsDiv.appendChild(requestItem);
    });
}

function acceptFriendRequest(requestId) {
    fetch(`/api/friend-requests/${requestId}/accept`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('已添加好友');
            loadFriendRequests();
            loadFriendRequestCount();
            loadFriends();
        } else {
            alert(data.error || '操作失败');
        }
    });
}

function rejectFriendRequest(requestId) {
    fetch(`/api/friend-requests/${requestId}/reject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            loadFriendRequests();
            loadFriendRequestCount();
        } else {
            alert(data.error || '操作失败');
        }
    });
}

function showFriendMenu(user, element) {
    const existingMenu = document.getElementById('friendMenu');
    if (existingMenu) {
        existingMenu.remove();
    }
    
    const menu = document.createElement('div');
    menu.id = 'friendMenu';
    menu.className = 'friend-menu';
    menu.innerHTML = `
        <button class="menu-item delete-friend">删除好友</button>
        <button class="menu-item cancel" onclick="closeFriendMenu()">取消</button>
    `;
    
    const rect = element.getBoundingClientRect();
    menu.style.left = rect.left + 'px';
    menu.style.top = rect.bottom + 'px';
    
    menu.querySelector('.delete-friend').addEventListener('click', () => removeFriendFromMenu(user.id, user.nickname));
    document.body.appendChild(menu);
    
    document.addEventListener('click', closeFriendMenuOnClick);
}

function closeFriendMenu() {
    const menu = document.getElementById('friendMenu');
    if (menu) {
        menu.remove();
    }
    document.removeEventListener('click', closeFriendMenuOnClick);
}

function closeFriendMenuOnClick(e) {
    const menu = document.getElementById('friendMenu');
    if (menu && !menu.contains(e.target)) {
        closeFriendMenu();
    }
}

function removeFriendFromMenu(userId, nickname) {
    if (!confirm(`确定要删除好友 ${nickname} 吗？`)) {
        closeFriendMenu();
        return;
    }

    fetch(`/api/friends/${userId}`, {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('已删除好友');
            closeFriendMenu();
            loadFriends();
            if (selectedUser && selectedUser.id === userId) {
                selectedUser = null;
                const messagesDiv = document.getElementById('messages');
                messagesDiv.innerHTML = '<div class="empty-state"><div class="empty-icon">💬</div><p>选择一个联系人开始聊天</p></div>';
                document.getElementById('contactName').textContent = '选择一个联系人开始聊天';
                document.getElementById('contactStatus').textContent = '';
                const messageInput = document.getElementById('messageInput');
                const sendBtn = document.getElementById('sendBtn');
                messageInput.disabled = true;
                sendBtn.disabled = true;
            }
        } else {
            alert(data.error || '删除失败');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('删除失败');
    });
}

function removeFriend() {
    if (!selectedUser) return;
    
    if (!confirm(`确定要删除好友 ${selectedUser.nickname} 吗？`)) {
        return;
    }

    fetch(`/api/friends/${selectedUser.id}`, {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('已删除好友');
            selectedUser = null;
            document.getElementById('removeFriendBtn').style.display = 'none';
            const messagesDiv = document.getElementById('messages');
            messagesDiv.innerHTML = '<div class="empty-state"><div class="empty-icon">💬</div><p>选择一个联系人开始聊天</p></div>';
            document.getElementById('contactName').textContent = '选择一个联系人开始聊天';
            document.getElementById('messageInput').disabled = true;
            document.getElementById('sendBtn').disabled = true;
            loadFriends();
        } else {
            alert(data.error || '操作失败');
        }
    });
}

function formatTime(timestamp) {
    const date = new Date(timestamp);
    const now = new Date();
    const diff = now - date;
    
    if (diff < 60000) {
        return '刚刚';
    } else if (diff < 3600000) {
        return `${Math.floor(diff / 60000)}分钟前`;
    } else if (diff < 86400000) {
        return `${Math.floor(diff / 3600000)}小时前`;
    } else {
        return `${date.getMonth() + 1}/${date.getDate()}`;
    }
}

function getCurrentUserId() {
    const userInfo = document.querySelector('.user-info');
    return userInfo ? userInfo.dataset.userId : null;
}

function renderUserList(users) {
    const userList = document.getElementById('userList');
    userList.innerHTML = '';
    window.allUsers = users;

    if (users.length === 0) {
        userList.innerHTML = '<div class="empty-state"><p>暂无好友</p><p style="font-size:12px;color:#999">点击"添加好友"搜索并添加好友</p></div>';
        return;
    }

    users.forEach(user => {
        const userItem = document.createElement('div');
        userItem.className = 'user-item';
        userItem.dataset.userId = user.id;
        
        const avatarHtml = user.avatar 
            ? `<div class="avatar"><img src="${escapeHtml(user.avatar)}" alt=""></div>`
            : `<div class="avatar">${escapeHtml(user.nickname ? user.nickname[0].toUpperCase() : '?')}</div>`;
        
        userItem.innerHTML = `
            ${avatarHtml}
            <div class="info">
                <div class="name">${escapeHtml(user.nickname)}</div>
                <div class="last-message" id="lastMsg-${user.id}"></div>
            </div>
        `;
        userItem.addEventListener('click', () => selectUser(user));
        
        let longPressTimer = null;
        userItem.addEventListener('mousedown', () => {
            longPressTimer = setTimeout(() => {
                showFriendMenu(user, userItem);
            }, 500);
        });
        userItem.addEventListener('mouseup', () => {
            clearTimeout(longPressTimer);
        });
        userItem.addEventListener('mouseleave', () => {
            clearTimeout(longPressTimer);
        });
        
        userItem.addEventListener('touchstart', () => {
            longPressTimer = setTimeout(() => {
                showFriendMenu(user, userItem);
            }, 500);
        });
        userItem.addEventListener('touchend', () => {
            clearTimeout(longPressTimer);
        });
        
        userList.appendChild(userItem);
        
        getLastMessage(user.id, (preview, timestamp) => {
            const lastMsgDiv = document.getElementById(`lastMsg-${user.id}`);
            if (lastMsgDiv) {
                if (preview) {
                    lastMsgDiv.textContent = preview;
                    lastMsgDiv.style.display = 'block';
                } else {
                    lastMsgDiv.style.display = 'none';
                }
            }
        });
    });
}

function filterUsers() {
    const searchTerm = document.getElementById('searchInput').value.toLowerCase();
    const userItems = document.querySelectorAll('.user-item');

    userItems.forEach(item => {
        const name = item.querySelector('.name').textContent.toLowerCase();
        item.style.display = name.includes(searchTerm) ? 'flex' : 'none';
    });
}

function selectUser(user) {
    selectedUser = user;

    document.querySelectorAll('.user-item').forEach(item => {
        item.classList.remove('active');
    });
    document.querySelector(`[data-user-id="${user.id}"]`)?.classList.add('active');

    const contactAvatar = document.getElementById('contactAvatar');
    if (user.avatar) {
        contactAvatar.innerHTML = `<img src="${escapeHtml(user.avatar)}" alt="">`;
    } else {
        contactAvatar.textContent = user.nickname ? user.nickname[0].toUpperCase() : '?';
    }
    document.getElementById('contactName').textContent = user.nickname;
    document.getElementById('contactStatus').textContent = '好友';
    document.getElementById('contactStatus').className = 'status online';

    const messageInput = document.getElementById('messageInput');
    const sendBtn = document.getElementById('sendBtn');
    messageInput.disabled = false;
    sendBtn.disabled = false;

    const messagesDiv = document.getElementById('messages');
    messagesDiv.replaceChildren();
    displayedMessageIds = [];

    loadMessages(user.id);
}

async function loadMessages(receiverId) {
    const requestId = ++messageRequest;
    try {
        const response = await fetch(`/api/messages/${receiverId}`, { cache: 'no-store' });
        if (!response.ok) return;
        const messages = await response.json();
        if (selectedUser?.id !== receiverId || requestId !== messageRequest || !Array.isArray(messages)) return;
        const append = displayedMessageIds.every((id, index) => messages[index]?.id === id);
        if (append && displayedMessageIds.length === messages.length) return;
        const list = document.getElementById('messages');
        if (!append) list.replaceChildren();
        messages.slice(append ? displayedMessageIds.length : 0).forEach(displayMessage);
        displayedMessageIds = messages.map(message => message.id);
        scrollToBottom();
    } catch (error) {
        console.error('Could not refresh the conversation.');
    }
}

function displayMessage(message) {
    const messagesDiv = document.getElementById('messages');
    const isSent = message.sender_id === getCurrentUserId();

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${isSent ? 'sent' : 'received'}`;

    const timestamp = new Date(message.timestamp);
    const timeStr = `${timestamp.getHours().toString().padStart(2, '0')}:${timestamp.getMinutes().toString().padStart(2, '0')}`;

    let mediaContent = '';
    if (message.file_url) {
        if (message.file_type === 'image') {
            mediaContent = `<a href="${escapeHtml(message.file_url)}" target="_blank"><img src="${escapeHtml(message.file_url)}" alt="图片" class="message-media message-image"></a>`;
        } else if (message.file_type === 'video') {
            mediaContent = `<video src="${escapeHtml(message.file_url)}" controls class="message-media message-video"></video>`;
        }
    }

    const textContent = message.content ? `<div class="message-text">${escapeHtml(message.content)}</div>` : '';

    const senderAvatar = message.sender_avatar;
    const senderNickname = message.sender_nickname || '未知用户';
    const avatarHtml = senderAvatar 
        ? `<div class="msg-avatar"><img src="${escapeHtml(senderAvatar)}" alt="${escapeHtml(senderNickname)}"></div>`
        : `<div class="msg-avatar">${escapeHtml(senderNickname[0].toUpperCase())}</div>`;

    messageDiv.innerHTML = `
        ${avatarHtml}
        <div class="content">
            ${!isSent ? `<div class="sender-name">${escapeHtml(senderNickname)}</div>` : ''}
            ${mediaContent}
            ${textContent}
            <div class="time">${timeStr}</div>
        </div>
    `;

    messagesDiv.appendChild(messageDiv);
}

function escapeHtml(text) {
    const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
    return String(text ?? '').replace(/[&<>"']/g, character => entities[character]);
}

async function sendMessage() {
    const input = document.getElementById('messageInput');
    const content = input.value.trim();
    const receiverId = selectedUser?.id;
    if (!content || !receiverId || sendingMessage) return;
    sendingMessage = true;
    try {
        await postJson(`/api/messages/${receiverId}`, { content });
        if (input.value.trim() === content && selectedUser?.id === receiverId) input.value = '';
        await loadMessages(receiverId);
    } catch (error) {
        alert(error.message || '消息发送失败');
    } finally {
        sendingMessage = false;
    }
}

async function handleFileSelect(event) {
    const file = event.target.files[0];
    const receiverId = selectedUser?.id;
    event.target.value = '';
    if (!file || !receiverId) return;
    if (uploadLimit && file.size > uploadLimit) {
        alert('文件不能超过 4 MiB。');
        return;
    }
    const formData = new FormData();
    formData.append('file', file);
    const button = document.querySelector('.file-upload-btn');
    const originalIcon = button.innerHTML;
    button.classList.add('uploading');
    button.innerHTML = '<span class="upload-spinner"></span>';
    event.target.disabled = true;
    try {
        const response = await fetch('/api/upload', { method: 'POST', body: formData });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || '上传失败');
        await postJson(`/api/messages/${receiverId}`, { file_type: result.type, file_url: result.url });
        await loadMessages(receiverId);
    } catch (error) {
        alert(error.message || '附件发送失败');
    } finally {
        event.target.disabled = false;
        button.classList.remove('uploading');
        button.innerHTML = originalIcon;
    }
}

function scrollToBottom() {
    const messagesDiv = document.getElementById('messages');
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

function initEmojiPanel() {
    const emojiTabs = document.querySelectorAll('.emoji-tab');
    emojiTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            emojiTabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            renderEmojiList(tab.dataset.category);
        });
    });
    
    renderEmojiList('smile');
}

function renderEmojiList(category) {
    const emojiList = document.getElementById('emojiList');
    emojiList.innerHTML = '';
    
    const emojis = emojiData[category] || [];
    emojis.forEach(emoji => {
        const emojiItem = document.createElement('div');
        emojiItem.className = 'emoji-item';
        emojiItem.textContent = emoji;
        emojiItem.addEventListener('click', () => {
            insertEmoji(emoji);
        });
        emojiList.appendChild(emojiItem);
    });
}

function toggleEmojiPanel() {
    const emojiPanel = document.getElementById('emojiPanel');
    emojiPanel.style.display = emojiPanel.style.display === 'none' ? 'block' : 'none';
}

function insertEmoji(emoji) {
    const messageInput = document.getElementById('messageInput');
    const startPos = messageInput.selectionStart;
    const endPos = messageInput.selectionEnd;
    const text = messageInput.value;
    
    messageInput.value = text.substring(0, startPos) + emoji + text.substring(endPos);
    messageInput.selectionStart = messageInput.selectionEnd = startPos + emoji.length;
    messageInput.focus();
}
