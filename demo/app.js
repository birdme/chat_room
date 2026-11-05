// DOM 元素
const authPage = document.getElementById('auth-page');
const mainPage = document.getElementById('main-page');
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const tabBtns = document.querySelectorAll('.tab-btn');
const sidebarTabs = document.querySelectorAll('.sidebar-tab');
const sidebarPanels = document.querySelectorAll('.sidebar-panel');
const chatPanels = document.querySelectorAll('.chat-panel');
const userItems = document.querySelectorAll('.user-item');
const roomItems = document.querySelectorAll('.room-item');
const createRoomBtn = document.getElementById('create-room-btn');
const createRoomModal = document.getElementById('create-room-modal');
const modalCloseBtns = document.querySelectorAll('.modal-close');
const confirmCreateRoom = document.getElementById('confirm-create-room');
const roomNameInput = document.getElementById('room-name-input');
const btnLogout = document.querySelector('.btn-logout');
const privateSend = document.getElementById('private-send');
const roomSend = document.getElementById('room-send');
const privateInput = document.getElementById('private-input');
const roomInput = document.getElementById('room-input');

// 切换登录/注册标签
tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        
        tabBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        
        if (tab === 'login') {
            loginForm.classList.add('active');
            registerForm.classList.remove('active');
        } else {
            loginForm.classList.remove('active');
            registerForm.classList.add('active');
        }
    });
});

// 登录表单提交
loginForm.addEventListener('submit', (e) => {
    e.preventDefault();
    // 模拟登录成功，切换到主界面
    authPage.classList.remove('active');
    mainPage.classList.add('active');
});

// 注册表单提交
registerForm.addEventListener('submit', (e) => {
    e.preventDefault();
    // 模拟注册成功，切换到登录
    alert('注册成功！请登录');
    document.querySelector('[data-tab="login"]').click();
});

// 切换侧边栏面板
sidebarTabs.forEach(tab => {
    tab.addEventListener('click', () => {
        const panel = tab.dataset.panel;
        
        sidebarTabs.forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        
        document.querySelectorAll('.sidebar-panel').forEach(p => p.classList.remove('active'));
        document.getElementById(panel + '-panel').classList.add('active');
    });
});

// 点击用户发起私聊
userItems.forEach(item => {
    item.addEventListener('click', () => {
        const username = item.querySelector('.username').textContent;
        const initial = username.charAt(0);
        
        // 取消其他选中状态
        userItems.forEach(u => u.classList.remove('active'));
        roomItems.forEach(r => r.classList.remove('active'));
        
        // 设置选中状态
        item.classList.add('active');
        
        // 更新私聊窗口头部
        const privateChatPanel = document.getElementById('private-chat-panel');
        privateChatPanel.querySelector('.chat-title .avatar').textContent = initial;
        privateChatPanel.querySelector('.chat-title span:nth-child(2)').textContent = username;
        
        // 显示私聊窗口
        chatPanels.forEach(p => p.classList.remove('active'));
        document.getElementById('private-chat-panel').classList.add('active');
        
        // 滚动到底部
        const messagesContainer = document.getElementById('private-messages');
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    });
});

// 点击聊天室加入群聊
roomItems.forEach(item => {
    item.addEventListener('click', () => {
        const roomName = item.querySelector('.room-name').textContent;
        
        // 取消其他选中状态
        userItems.forEach(u => u.classList.remove('active'));
        roomItems.forEach(r => r.classList.remove('active'));
        
        // 设置选中状态
        item.classList.add('active');
        
        // 更新聊天室窗口头部
        const roomChatPanel = document.getElementById('room-chat-panel');
        roomChatPanel.querySelector('.chat-title .room-icon').textContent = '💬';
        roomChatPanel.querySelector('.chat-title span:nth-child(2)').textContent = roomName;
        
        // 显示聊天室窗口
        chatPanels.forEach(p => p.classList.remove('active'));
        document.getElementById('room-chat-panel').classList.add('active');
        
        // 滚动到底部
        const messagesContainer = document.getElementById('room-messages');
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    });
});

// 点击欢迎面板返回
document.getElementById('welcome-panel').addEventListener('click', () => {
    userItems.forEach(u => u.classList.remove('active'));
    roomItems.forEach(r => r.classList.remove('active'));
});

// 创建聊天室弹窗
createRoomBtn.addEventListener('click', () => {
    createRoomModal.classList.add('active');
    roomNameInput.focus();
});

// 关闭弹窗
modalCloseBtns.forEach(btn => {
    btn.addEventListener('click', () => {
        createRoomModal.classList.remove('active');
        roomNameInput.value = '';
    });
});

// 点击弹窗背景关闭
createRoomModal.addEventListener('click', (e) => {
    if (e.target === createRoomModal) {
        createRoomModal.classList.remove('active');
        roomNameInput.value = '';
    }
});

// 确认创建聊天室
confirmCreateRoom.addEventListener('click', () => {
    const roomName = roomNameInput.value.trim();
    
    if (!roomName) {
        alert('请输入聊天室名称');
        return;
    }
    
    if (roomName.length > 50) {
        alert('聊天室名称不能超过50个字符');
        return;
    }
    
    // 添加新聊天室到列表
    const roomList = document.querySelector('.room-list');
    const newRoomItem = document.createElement('li');
    newRoomItem.className = 'room-item';
    newRoomItem.dataset.roomId = Date.now();
    newRoomItem.innerHTML = `<span class="room-icon">💬</span>
        <div class="room-detail">
            <span class="room-name"></span>
            <span class="room-members">1人</span>
        </div>
    `;
    roomList.appendChild(newRoomItem);
    
    // 添加点击事件
    newRoomItem.addEventListener('click', function() {
        const roomName = this.querySelector('.room-name').textContent;
        
        userItems.forEach(u => u.classList.remove('active'));
        roomItems.forEach(r => r.classList.remove('active'));
        
        this.classList.add('active');
        
        const roomChatPanel = document.getElementById('room-chat-panel');
        roomChatPanel.querySelector('.chat-title .room-icon').textContent = '💬';
        roomChatPanel.querySelector('.chat-title span:nth-child(2)').textContent = roomName;
        roomChatPanel.querySelector('.member-count').textContent = '(1人)';
        
        chatPanels.forEach(p => p.classList.remove('active'));
        document.getElementById('room-chat-panel').classList.add('active');
        
        const messagesContainer = document.getElementById('room-messages');
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    });
    
    // 关闭弹窗
    createRoomModal.classList.remove('active');
    roomNameInput.value = '';
    
    alert(`聊天室 "${roomName}" 创建成功！`);
});

// 发送私聊消息
function sendPrivateMessage() {
    const content = privateInput.value.trim();
    
    if (!content) return;
    
    const messagesContainer = document.getElementById('private-messages');
    const time = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message sent';
    messageDiv.innerHTML = `<div class="message-content">
            <div class="message-header">
                <span class="sender">我</span>
                <span class="time"></span>
            </div>
            <div class="message-body"></div>
        </div>
        <div class="avatar">张</div>`;
    
    messagesContainer.appendChild(messageDiv);
    privateInput.value = '';
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

privateSend.addEventListener('click', sendPrivateMessage);
privateInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        sendPrivateMessage();
    }
});

// 发送群聊消息
function sendRoomMessage() {
    const content = roomInput.value.trim();
    
    if (!content) return;
    
    const messagesContainer = document.getElementById('room-messages');
    const time = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message sent';
    messageDiv.innerHTML = `<div class="message-content">
            <div class="message-header">
                <span class="sender">我</span>
                <span class="time"></span>
            </div>
            <div class="message-body"></div>
        </div>
        <div class="avatar">张</div>`;
    
    messagesContainer.appendChild(messageDiv);
    roomInput.value = '';
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

roomSend.addEventListener('click', sendRoomMessage);
roomInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        sendRoomMessage();
    }
});

// 退出登录
btnLogout.addEventListener('click', () => {
    if (confirm('确定要退出登录吗？')) {
        mainPage.classList.remove('active');
        authPage.classList.add('active');
        loginForm.reset();
    }
});

// 模拟文件上传按钮点击
document.querySelectorAll('.btn-attach').forEach(btn => {
    btn.addEventListener('click', () => {
        alert('文件上传功能演示：\n\n支持发送图片、文档等文件\n大小限制：50MB');
    });
});

// 页面加载完成后滚动消息到底部
window.addEventListener('load', () => {
    const privateMessages = document.getElementById('private-messages');
    const roomMessages = document.getElementById('room-messages');
    
    privateMessages.scrollTop = privateMessages.scrollHeight;
    roomMessages.scrollTop = roomMessages.scrollHeight;
});

console.log('内网聊天室 Web Demo 已加载');






