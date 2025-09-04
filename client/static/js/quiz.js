document.addEventListener('DOMContentLoaded', function() {
    // 从URL获取游戏代码
    const urlParams = new URLSearchParams(window.location.search);
    const quizCode = window.location.pathname.split('/').pop();
    
    // 从localStorage获取参与者信息
    let participantId = localStorage.getItem('participantId');
    let participantName = localStorage.getItem('participantName');
    
    // 如果没有参与者信息，使用默认值
    if (!participantId) {
        participantId = 'participant_' + Date.now();
        localStorage.setItem('participantId', participantId);
    }
    
    if (!participantName) {
        participantName = '参与者' + Math.floor(Math.random() * 1000);
        localStorage.setItem('participantName', participantName);
    }
    
    // 元素引用
    const quizTitleElement = document.getElementById('quizTitle');
    const waitingScreen = document.getElementById('waitingScreen');
    const questionScreen = document.getElementById('questionScreen');
    const answerFeedbackScreen = document.getElementById('answerFeedbackScreen');
    const gameOverScreen = document.getElementById('gameOverScreen');
    
    // 问题相关元素
    const questionNumberElement = document.getElementById('questionNumber');
    const timerElement = document.getElementById('timer');
    const questionTextElement = document.getElementById('questionText');
    const optionsGridElement = document.querySelector('.options-grid');
    
    // 答案反馈相关元素
    const correctFeedbackElement = document.getElementById('correctFeedback');
    const incorrectFeedbackElement = document.getElementById('incorrectFeedback');
    const correctAnswerElement = document.getElementById('correctAnswer');
    const newScoreElement = document.getElementById('newScore');
    
    // 游戏结束相关元素
    const leaderboardElement = document.getElementById('leaderboard');
    
    // 跟踪当前分数
    let currentScore = 0;
    newScoreElement.textContent = currentScore;
    
    // 创建Socket.IO连接
    console.log('创建Socket.IO连接');
    const socket = io();
    
    // 适配移动端的触摸事件处理
    function setupTouchEvents() {
        // 检测是否为移动设备
        const isMobile = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent);
        
        if (isMobile) {
            // 为按钮添加更大的触摸区域
            const buttons = document.querySelectorAll('button, .btn, .answer-option');
            buttons.forEach(btn => {
                btn.style.webkitTapHighlightColor = 'transparent'; // 移除点击高亮
                btn.style.touchAction = 'manipulation'; // 禁用双击缩放
            });
            
            // 为选项添加触摸反馈
            if (optionsGridElement) {
                optionsGridElement.addEventListener('touchstart', function(e) {
                    const target = e.target.closest('.answer-option');
                    if (target) {
                        target.style.transform = 'scale(0.98)';
                    }
                });
                
                optionsGridElement.addEventListener('touchend', function(e) {
                    const target = e.target.closest('.answer-option');
                    if (target) {
                        target.style.transform = '';
                    }
                });
            }
        }
    }
    
    // 初始化触摸事件处理
    setupTouchEvents();
    
    // 添加Socket.IO连接状态监听器
    socket.on('connect', function() {
        console.log('Socket.IO连接成功');
    });
    
    socket.on('connect_error', function(error) {
        console.error('Socket.IO连接错误:', error);
        alert('无法连接到游戏服务器，请刷新页面重试');
    });
    
    socket.on('disconnect', function(reason) {
        console.log('Socket.IO连接断开:', reason);
        clearInterval(timerInterval);
        alert('与服务器断开连接');
    });
    
    socket.on('error', function(error) {
        console.error('Socket.IO错误:', error);
    });
    let currentQuestion = null;
    let timerInterval = null;
    let selectedOption = null;
    
    // 发送加入游戏请求
    socket.emit('join_quiz', {
        quiz_code: quizCode,
        participant_name: participantName,
        participant_id: participantId,
        role: 'participant'
    });
    
    // 监听加入成功响应
    socket.on('joined_quiz', function(data) {
        console.log('加入游戏成功', data);
        quizTitleElement.textContent = data.quiz_title;
    });
    
    // 监听游戏错误
    socket.on('quiz_error', function(data) {
        console.error('游戏错误:', data.error);
        alert('游戏错误: ' + data.error);
    });
    
    // 监听游戏未找到
    socket.on('quiz_not_found', function(data) {
        console.error('游戏未找到:', data.error);
        alert('游戏未找到: ' + data.error);
        window.location.href = '/join';
    });
    
    // 监听答案错误
    socket.on('answer_error', function(data) {
        console.error('答案错误:', data.error);
        alert('答案提交错误: ' + data.error);
    });
    
    // 监听游戏开始
    socket.on('quiz_started', function(data) {
        console.log('游戏开始', data);
        quizTitleElement.textContent = data.quiz_title;
        // 显示等待新问题的提示
        waitingScreen.querySelector('p').textContent = '等待第一个问题...';
    });

    // 监听新问题
    socket.on('new_question', function(data) {
        console.log('收到新问题', data);
        currentQuestion = data;
        selectedOption = null;
        
        // 显示问题屏幕
        waitingScreen.classList.add('d-none');
        answerFeedbackScreen.classList.add('d-none');
        gameOverScreen.classList.add('d-none');
        questionScreen.classList.remove('d-none');
        
        // 设置问题内容
        questionNumberElement.textContent = `问题 ${data.question_number}/${data.total_questions}`;
        questionTextElement.textContent = data.question_text;
        
        // 清空并添加选项
        optionsGridElement.innerHTML = '';
        data.options.forEach(option => {
            const optionElement = document.createElement('div');
            optionElement.className = 'answer-option';
            optionElement.dataset.optionId = option.id;
            optionElement.textContent = option.text;
            
            // 添加点击事件
            optionElement.addEventListener('click', function() {
                if (!selectedOption) {
                    // 移除其他选项的选中状态
                    document.querySelectorAll('.answer-option').forEach(opt => {
                        opt.classList.remove('selected');
                    });
                    
                    // 设置当前选项为选中
                    this.classList.add('selected');
                    selectedOption = option.id;
                    
                    // 提交答案
                    submitAnswer();
                }
            });
            
            optionsGridElement.appendChild(optionElement);
        });
        
        // 开始倒计时
        startTimer(30);
    });
    
    // 提交答案
    function submitAnswer() {
        if (selectedOption && currentQuestion) {
            socket.emit('submit_answer', {
                quiz_code: quizCode,
                participant_id: participantId,
                question_id: currentQuestion.question_id,
                option_id: selectedOption
            });
        }
    }
    
    // 监听答案结果
    socket.on('answer_result', function(data) {
        // 清除计时器
        clearInterval(timerInterval);
        
        // 更新分数
        currentScore = data.new_score;
        newScoreElement.textContent = currentScore;
        
        // 显示正确/错误反馈
        correctFeedbackElement.classList.add('d-none');
        incorrectFeedbackElement.classList.add('d-none');
        
        if (data.is_correct) {
            correctFeedbackElement.classList.remove('d-none');
            // 高亮正确选项
            highlightAnswer(true, selectedOption);
        } else {
            incorrectFeedbackElement.classList.remove('d-none');
            // 查找正确选项文本
            const correctOption = currentQuestion.options.find(option => option.id === data.correct_option_id);
            if (correctOption) {
                correctAnswerElement.textContent = correctOption.text;
            }
            // 高亮正确和错误选项
            highlightAnswer(false, selectedOption, data.correct_option_id);
        }
        
        // 显示反馈屏幕
        questionScreen.classList.add('d-none');
        answerFeedbackScreen.classList.remove('d-none');
    });
    
    // 高亮答案选项
    function highlightAnswer(isCorrect, selectedOptionId, correctOptionId = null) {
        const options = document.querySelectorAll('.answer-option');
        options.forEach(option => {
            if (option.dataset.optionId == selectedOptionId) {
                option.classList.add(isCorrect ? 'correct' : 'incorrect');
            } else if (correctOptionId && option.dataset.optionId == correctOptionId) {
                option.classList.add('correct');
            }
        });
    }
    
    // 监听游戏结束
    socket.on('quiz_over', function(data) {
        // 显示游戏结束屏幕
        questionScreen.classList.add('d-none');
        answerFeedbackScreen.classList.add('d-none');
        gameOverScreen.classList.remove('d-none');
        
        // 清空并添加排行榜
        leaderboardElement.innerHTML = '';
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
            
            leaderboardElement.appendChild(leaderboardItem);
        });
        
        // 清除localStorage中的参与者信息
        localStorage.removeItem('participantId');
        localStorage.removeItem('participantName');
    });
    
    // 开始倒计时
    function startTimer(seconds) {
        let timeLeft = seconds;
        timerElement.textContent = timeLeft;
        timerElement.classList.remove('time-low');
        
        clearInterval(timerInterval);
        timerInterval = setInterval(function() {
            timeLeft--;
            timerElement.textContent = timeLeft;
            
            // 当时间少于5秒时，添加视觉警告效果
            if (timeLeft <= 5 && timeLeft > 0) {
                timerElement.classList.add('time-low');
            }
            
            if (timeLeft <= 0) {
                clearInterval(timerInterval);
                timerElement.classList.remove('time-low');
                
                // 如果没有选择答案，提交一个空答案
                if (!selectedOption && currentQuestion) {
                    submitAnswer();
                }
            }
        }, 1000);
    }
    
});