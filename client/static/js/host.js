document.addEventListener('DOMContentLoaded', function() {
    // 从URL获取游戏代码
    const quizCode = window.location.pathname.split('/').pop();
    
    // 元素引用
    const quizTitleElement = document.getElementById('quizTitle');
    const quizCodeElement = document.getElementById('quizCode');
    const displayQuizCodeElement = document.getElementById('displayQuizCode');
    const createdByElement = document.getElementById('createdBy');
    const participantCountElement = document.getElementById('participantCount');
    
    // 屏幕引用
    const preparationScreen = document.getElementById('preparationScreen');
    const gameScreen = document.getElementById('gameScreen');
    const hostGameOverScreen = document.getElementById('hostGameOverScreen');
    
    // 参与者列表相关元素
    const participantListElement = document.getElementById('participantList');
    const startGameBtn = document.getElementById('startGameBtn');
    
    // 游戏进行相关元素
    const hostQuestionNumberElement = document.getElementById('hostQuestionNumber');
    const hostTimerElement = document.getElementById('hostTimer');
    const hostQuestionTextElement = document.getElementById('hostQuestionText');
    const hostOptionsElement = document.getElementById('hostOptions');
    const answerStatsElement = document.getElementById('answerStats');
    const statsContainerElement = document.querySelector('.stats-container');
    const liveScoresElement = document.getElementById('liveScores');
    const nextQuestionBtn = document.getElementById('nextQuestionBtn');
    
    // 游戏结束相关元素
    const hostLeaderboardElement = document.getElementById('hostLeaderboard');
    
    // 设置显示信息
    // quizCodeElement.textContent = quizCode; // 这个元素在HTML中不存在
    displayQuizCodeElement.textContent = quizCode;
    // participantCountElement.textContent = '0'; // 这个元素在HTML中不存在
    
    // 创建Socket.IO连接
    const socket = io();
    let participants = [];
    let currentQuestion = null;
    let answerStats = {};
    let timerInterval = null;
    
    // 发送加入游戏请求（作为主持人）
    socket.emit('join_quiz', {
        quiz_code: quizCode,
        role: 'host'
    });
    
    // 监听主持人加入成功响应
    socket.on('host_joined', function(data) {
        quizTitleElement.textContent = data.quiz_title;
        
        // 设置参与者列表
        if (data.participants && data.participants.length > 0) {
            // 规范化参与者数据结构 - 确保处理name字段
            participants = data.participants.filter(p => p.role !== 'host').map(p => ({
                id: p.id,
                name: p.name || p.participant_name || '未知用户',
                score: p.score || 0
            }));
            updateParticipantList();
        }
        
        // 从API获取更多游戏信息
        fetch(`/api/quiz/${quizCode}`)
            .then(response => response.json())
            .then(data => {
                if (createdByElement) createdByElement.textContent = data.created_by;
            })
            .catch(error => {
                console.error('获取游戏信息失败:', error);
            });
    });
    
    // 监听新参与者加入
    socket.on('participant_joined', function(data) {
        // 过滤掉主持人角色，只添加真正的参与者
        if (data.role === 'host') return;
        
        // 规范化参与者数据结构 - 确保处理name字段
        const participantData = {
            id: data.participant_id || data.id,
            name: data.participant_name || data.name || '未知用户',
            score: data.score || 0
        };
        
        // 检查参与者是否已存在
        const existingIndex = participants.findIndex(p => p.id === participantData.id);
        if (existingIndex === -1) {
            participants.push(participantData);
        } else {
            participants[existingIndex] = participantData;
        }
        
        updateParticipantList();
    });
    
    // 更新参与者列表
    function updateParticipantList() {
        participantListElement.innerHTML = '';
        
        if (participants.length === 0) {
            const emptyItem = document.createElement('li');
            emptyItem.className = 'list-group-item text-center text-muted py-3';
            emptyItem.innerHTML = '<i class="bi bi-users-slash me-2"></i> 暂无参与者加入';
            participantListElement.appendChild(emptyItem);
        } else {
            // 显示参与者数量
            const countItem = document.createElement('li');
            countItem.className = 'list-group-item bg-indigo-50 text-center text-indigo-800 font-medium';
            countItem.innerHTML = `<i class="bi bi-people me-2"></i> 共 ${participants.length} 名参与者`;
            participantListElement.appendChild(countItem);
            
            participants.forEach(participant => {
                const listItem = document.createElement('li');
                listItem.className = 'list-group-item d-flex justify-content-between align-items-center bg-white rounded-lg shadow-sm hover:shadow-md transition-all duration-200 border-l-4 border-indigo-400';
                listItem.innerHTML = `
                    <span class="font-medium text-gray-800"><i class="bi bi-person-circle me-2 text-indigo-500"></i>${participant.name || '未知用户'}</span>
                    <span class="badge bg-gradient-to-r from-indigo-500 to-purple-500 text-white font-semibold px-3 py-1">${participant.score}</span>
                `;
                participantListElement.appendChild(listItem);
            });
        }
    }
    
    // 监听答案提交
    socket.on('answer_submitted', function(data) {
        // 更新参与者分数
        const participantIndex = participants.findIndex(p => p.id === data.participant_id);
        if (participantIndex !== -1) {
            participants[participantIndex].score = data.new_score;
            
            // 按分数排序
            participants.sort((a, b) => b.score - a.score);
            
            // 更新实时分数显示
            updateLiveScores();
        }
        
        // 更新答案统计
        if (!answerStats[data.option_id]) {
            answerStats[data.option_id] = 0;
        }
        answerStats[data.option_id]++;
        
        // 显示答案统计
        updateAnswerStats();
        
        // 如果所有参与者都已提交答案，显示下一题按钮
        checkAllAnswersSubmitted();
    });
    
    // 更新实时分数显示
    function updateLiveScores() {
        liveScoresElement.innerHTML = '';
        
        participants.forEach((participant, index) => {
            const rankText = index === 0 ? '🥇' : index === 1 ? '🥈' : index === 2 ? '🥉' : (index + 1);
            
            const listItem = document.createElement('li');
            listItem.className = 'list-group-item d-flex justify-content-between align-items-center';
            listItem.innerHTML = `
                <div class="d-flex align-items-center gap-2">
                    <span>${rankText}</span>
                    <span>${participant.name}</span>
                </div>
                <span class="badge bg-primary rounded-pill">${participant.score}</span>
            `;
            
            // 为前三名添加特殊样式
            if (index < 3) {
                listItem.classList.add('font-weight-bold');
            }
            
            liveScoresElement.appendChild(listItem);
        });
    }
    
    // 更新答案统计
    function updateAnswerStats() {
        if (!currentQuestion) return;
        
        statsContainerElement.innerHTML = '';
        
        const totalAnswers = Object.values(answerStats).reduce((sum, count) => sum + count, 0);
        
        currentQuestion.options.forEach(option => {
            const count = answerStats[option.id] || 0;
            const percentage = totalAnswers > 0 ? Math.round((count / totalAnswers) * 100) : 0;
            
            const statItem = document.createElement('div');
            statItem.className = 'stat-item';
            statItem.innerHTML = `
                <div style="min-width: 100px;">${option.text}</div>
                <div class="stat-bar">
                    <div class="stat-fill" style="width: ${percentage}%"></div>
                </div>
                <div class="stat-percentage">${count} (${percentage}%)</div>
            `;
            
            statsContainerElement.appendChild(statItem);
        });
        
        // 显示答案统计区域
        answerStatsElement.classList.remove('d-none');
    }
    
    // 检查是否所有参与者都已提交答案
    function checkAllAnswersSubmitted() {
        if (participants.length === 0) return;
        
        const totalAnswers = Object.values(answerStats).reduce((sum, count) => sum + count, 0);
        
        if (totalAnswers >= participants.length) {
            // 清除计时器
            clearInterval(timerInterval);
            
            // 显示下一题按钮
            nextQuestionBtn.classList.remove('d-none');
        }
    }
    
    // 监听新问题
    socket.on('new_question', function(data) {
        currentQuestion = data;
        answerStats = {};
        
        // 显示游戏屏幕
        preparationScreen.classList.add('d-none');
        hostGameOverScreen.classList.add('d-none');
        gameScreen.classList.remove('d-none');
        
        // 隐藏答案统计和下一题按钮
        answerStatsElement.classList.add('d-none');
        nextQuestionBtn.classList.add('d-none');
        
        // 设置问题内容
        hostQuestionNumberElement.textContent = `问题 ${data.question_number}/${data.total_questions}`;
        hostQuestionTextElement.textContent = data.question_text;
        
        // 清空并添加选项
        hostOptionsElement.innerHTML = '';
        data.options.forEach(option => {
            const optionElement = document.createElement('div');
            optionElement.className = 'answer-option';
            optionElement.dataset.optionId = option.id;
            optionElement.textContent = option.text;
            
            hostOptionsElement.appendChild(optionElement);
        });
        
        // 开始倒计时
        startTimer(30);
        
        // 更新实时分数显示
        updateLiveScores();
    });
    
    // 监听游戏结束
    socket.on('quiz_over', function(data) {
        // 清除计时器
        clearInterval(timerInterval);
        
        // 显示游戏结束屏幕
        gameScreen.classList.add('d-none');
        hostGameOverScreen.classList.remove('d-none');
        
        // 清空并添加排行榜
        hostLeaderboardElement.innerHTML = '';
        data.leaderboard.forEach((participant, index) => {
            const rankClass = index < 3 ? 'leaderboard-rank top' : 'leaderboard-rank';
            
            const rankText = index === 0 ? '🥇' : index === 1 ? '🥈' : index === 2 ? '🥉' : (index + 1);
            
            const leaderboardItem = document.createElement('div');
            leaderboardItem.className = 'leaderboard-item';
            leaderboardItem.innerHTML = `
                <div class="${rankClass}">${rankText}</div>
                <div class="leaderboard-name">${participant.name}</div>
                <div class="leaderboard-score">${participant.score}</div>
            `;
            
            hostLeaderboardElement.appendChild(leaderboardItem);
        });
    });
    
    // 开始倒计时
    function startTimer(seconds) {
        let timeLeft = seconds;
        hostTimerElement.textContent = timeLeft;
        
        clearInterval(timerInterval);
        timerInterval = setInterval(function() {
            timeLeft--;
            hostTimerElement.textContent = timeLeft;
            
            if (timeLeft <= 0) {
                clearInterval(timerInterval);
                
                // 显示答案统计和下一题按钮
                updateAnswerStats();
                nextQuestionBtn.classList.remove('d-none');
            }
        }, 1000);
    }
    
    // 开始游戏按钮点击事件
    startGameBtn.addEventListener('click', function() {
        if (participants.length === 0) {
            alert('请等待至少一名参与者加入游戏');
            return;
        }
        
        socket.emit('start_quiz', {
            quiz_code: quizCode
        });
    });
    
    // 下一题按钮点击事件
    nextQuestionBtn.addEventListener('click', function() {
        socket.emit('next_question', {
            quiz_code: quizCode
        });
    });
    
    // 监听连接断开
    socket.on('disconnect', function() {
        clearInterval(timerInterval);
        alert('与服务器断开连接');
    });
});