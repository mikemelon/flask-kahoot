document.addEventListener('DOMContentLoaded', function() {
    const joinQuizForm = document.getElementById('joinQuizForm');
    const quizCodeInput = document.getElementById('quizCode');
    const participantNameInput = document.getElementById('participantName');
    
    // 适配移动端的触摸事件处理
    function setupTouchEvents() {
        // 检测是否为移动设备
        const isMobile = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent);
        
        if (isMobile) {
            // 为按钮添加更大的触摸区域
            const buttons = document.querySelectorAll('button, .btn');
            buttons.forEach(btn => {
                btn.style.webkitTapHighlightColor = 'transparent'; // 移除点击高亮
                btn.style.touchAction = 'manipulation'; // 禁用双击缩放
            });
            
            // 为输入框添加触摸优化
            const inputs = document.querySelectorAll('input');
            inputs.forEach(input => {
                // 防止iOS上的自动缩放
                input.addEventListener('focus', function() {
                    document.body.style.zoom = '1';
                });
            });
        }
    }
    
    // 初始化触摸事件处理
    setupTouchEvents();
    
    // 自动将输入的游戏代码转换为大写
    quizCodeInput.addEventListener('input', function() {
        this.value = this.value.toUpperCase();
    });
    
    // 处理表单提交
    joinQuizForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const quizCode = quizCodeInput.value.trim();
        const participantName = participantNameInput.value.trim();
        
        // 显示提交中状态
        const submitBtn = this.querySelector('button[type="submit"]');
        const originalBtnText = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="bi bi-spinner bi-spin mr-2"></i> 加入中...';
        
        // 验证输入
        if (!quizCode || quizCode.length !== 6) {
            alert('请输入6位游戏代码');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
            return;
        }
        
        if (!participantName) {
            alert('请输入您的名称');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
            return;
        }
        
        // 创建Socket.IO连接
        const socket = io();
        
        // 准备加入游戏的数据
        const joinData = {
            quiz_code: quizCode,
            participant_name: participantName,
            role: 'participant'
        };
        
        // 如果存在当前用户ID（已登录），添加到数据中
        const currentUserIdInput = document.getElementById('currentUserId');
        if (currentUserIdInput) {
            joinData.user_id = currentUserIdInput.value;
        }
        
        // 发送加入游戏请求
        socket.emit('join_quiz', joinData);
        
        // 监听加入成功响应
        socket.on('joined_quiz', function(data) {
            // 存储参与者ID到localStorage
            localStorage.setItem('participantId', data.participant_id);
            localStorage.setItem('participantName', participantName);
            
            // 重定向到游戏页面
            window.location.href = `/quiz/${quizCode}`;
        });
        
        // 监听游戏未找到错误
        socket.on('quiz_not_found', function(data) {
            alert('未找到该游戏代码，请确认后重试');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
        });
        
        // 监听其他错误
        socket.on('join_error', function(data) {
            alert('加入游戏失败: ' + data.error);
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
        });
        
        // 监听连接断开
        socket.on('connect_error', function(error) {
            console.log('与服务器连接失败:', error);
            alert('连接服务器失败，请检查网络后重试');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
        });
        
        socket.on('disconnect', function() {
            console.log('与服务器断开连接');
        });
    });
});