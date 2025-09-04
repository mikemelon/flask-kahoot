// 创建游戏页面的JavaScript逻辑

// 等待DOM内容加载完成
document.addEventListener('DOMContentLoaded', function() {
    // 添加问题按钮事件监听
    const addQuestionBtn = document.getElementById('addQuestionBtn');
    const questionsContainer = document.getElementById('questionsContainer');
    let questionCount = 1;
    
    // 添加新问题
    addQuestionBtn.addEventListener('click', function() {
        questionCount++;
        const questionHTML = `
            <div class="question-block mb-6 p-4 border border-gray-200 rounded-lg shadow-sm">
                <div class="flex justify-between items-center mb-3">
                    <h4 class="text-lg font-semibold text-gray-700">问题 ${questionCount}</h4>
                    <button type="button" class="delete-question-btn text-red-500 hover:text-red-700 transition-colors">
                        <i class="bi bi-trash"></i> 删除
                    </button>
                </div>
                <div class="mb-4">
                    <div class="row items-center">
                        <div class="col-md-2">
                            <label for="questionText${questionCount}" class="form-label block text-gray-700 mb-0">问题内容</label>
                        </div>
                        <div class="col-md-10">
                            <div class="input-group">
                                <span class="input-group-text text-gray-400 bg-white border-right-0">
                                    <i class="bi bi-question-circle"></i>
                                </span>
                                <input type="text" class="form-control question-text rounded-start-0" id="questionText${questionCount}" placeholder="输入问题内容" required>
                            </div>
                        </div>
                    </div>
                </div>
                <div class="options-container">
                    <div class="option mb-3">
                        <div class="row items-center">
                            <div class="col-md-2">
                                <label for="optionA${questionCount}" class="form-label block text-gray-700 mb-0">选项 A</label>
                            </div>
                            <div class="col-md-9">
                                <div class="input-group">
                                    <span class="input-group-text text-gray-400 bg-white border-right-0">
                                        <i class="bi bi-square"></i>
                                    </span>
                                    <input type="text" class="form-control option-text rounded-start-0" id="optionA${questionCount}" placeholder="输入选项内容" required>
                                </div>
                            </div>
                            <div class="col-md-1 text-center">
                                <label class="inline-flex items-center cursor-pointer justify-center">
                                    <input type="radio" name="correctOption${questionCount}" value="A" class="form-check-input" required>
                                    <span class="ml-2 text-gray-600">正确</span>
                                </label>
                            </div>
                        </div>
                    </div>
                    <div class="option mb-3">
                        <div class="row items-center">
                            <div class="col-md-2">
                                <label for="optionB${questionCount}" class="form-label block text-gray-700 mb-0">选项 B</label>
                            </div>
                            <div class="col-md-9">
                                <div class="input-group">
                                    <span class="input-group-text text-gray-400 bg-white border-right-0">
                                        <i class="bi bi-square"></i>
                                    </span>
                                    <input type="text" class="form-control option-text rounded-start-0" id="optionB${questionCount}" placeholder="输入选项内容" required>
                                </div>
                            </div>
                            <div class="col-md-1 text-center">
                                <label class="inline-flex items-center cursor-pointer justify-center">
                                    <input type="radio" name="correctOption${questionCount}" value="B" class="form-check-input" required>
                                    <span class="ml-2 text-gray-600">正确</span>
                                </label>
                            </div>
                        </div>
                    </div>
                    <div class="option mb-3">
                        <div class="row items-center">
                            <div class="col-md-2">
                                <label for="optionC${questionCount}" class="form-label block text-gray-700 mb-0">选项 C</label>
                            </div>
                            <div class="col-md-9">
                                <div class="input-group">
                                    <span class="input-group-text text-gray-400 bg-white border-right-0">
                                        <i class="bi bi-square"></i>
                                    </span>
                                    <input type="text" class="form-control option-text rounded-start-0" id="optionC${questionCount}" placeholder="输入选项内容" required>
                                </div>
                            </div>
                            <div class="col-md-1 text-center">
                                <label class="inline-flex items-center cursor-pointer justify-center">
                                    <input type="radio" name="correctOption${questionCount}" value="C" class="form-check-input" required>
                                    <span class="ml-2 text-gray-600">正确</span>
                                </label>
                            </div>
                        </div>
                    </div>
                    <div class="option mb-3">
                        <div class="row items-center">
                            <div class="col-md-2">
                                <label for="optionD${questionCount}" class="form-label block text-gray-700 mb-0">选项 D</label>
                            </div>
                            <div class="col-md-9">
                                <div class="input-group">
                                    <span class="input-group-text text-gray-400 bg-white border-right-0">
                                        <i class="bi bi-square"></i>
                                    </span>
                                    <input type="text" class="form-control option-text rounded-start-0" id="optionD${questionCount}" placeholder="输入选项内容" required>
                                </div>
                            </div>
                            <div class="col-md-1 text-center">
                                <label class="inline-flex items-center cursor-pointer justify-center">
                                    <input type="radio" name="correctOption${questionCount}" value="D" class="form-check-input" required>
                                    <span class="ml-2 text-gray-600">正确</span>
                                </label>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        questionsContainer.insertAdjacentHTML('beforeend', questionHTML);
        
        // 为新添加的删除按钮添加事件监听
        const newDeleteButton = questionsContainer.lastElementChild.querySelector('.delete-question-btn');
        newDeleteButton.onclick = function() {
            deleteQuestion(this);
        };
    });
    
    // 删除问题
    function deleteQuestion(button) {
        const questionBlock = button.closest('.question-block');
        questionBlock.remove();
        updateQuestionNumbers();
    }
    
    // 更新问题编号
    function updateQuestionNumbers() {
        const questionBlocks = document.querySelectorAll('.question-block');
        questionCount = questionBlocks.length;
        
        questionBlocks.forEach((block, index) => {
            const questionNumber = index + 1;
            block.querySelector('h4').textContent = `问题 ${questionNumber}`;
            
            // 更新输入框的ID和标签的for属性
            const questionText = block.querySelector('.question-text');
            questionText.id = `questionText${questionNumber}`;
            questionText.previousElementSibling.setAttribute('for', `questionText${questionNumber}`);
            
            const options = block.querySelectorAll('.option');
            const optionLabels = ['A', 'B', 'C', 'D'];
            
            options.forEach((option, optIndex) => {
                const optionText = option.querySelector('.option-text');
                const optionLabel = optionLabels[optIndex];
                optionText.id = `option${optionLabel}${questionNumber}`;
                optionText.previousElementSibling.setAttribute('for', `option${optionLabel}${questionNumber}`);
                
                // 更新单选按钮的name属性
                const radioInput = option.querySelector('input[type="radio"]');
                radioInput.name = `correctOption${questionNumber}`;
            });
        });
    }
    
    // 表单提交处理
    const createQuizForm = document.getElementById('createQuizForm');
    createQuizForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        // 显示提交中状态
        const submitBtn = this.querySelector('button[type="submit"]');
        const originalBtnText = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="bi bi-spinner bi-spin mr-2"></i> 创建中...';
        
        const quizTitle = document.getElementById('quizTitle').value;
        const createdBy = document.getElementById('createdBy').value;
        const questionTimeLimit = document.getElementById('questionTimeLimit').value;
        const pointSystem = document.getElementById('pointSystem').value;
        
        const questions = [];
        const questionBlocks = document.querySelectorAll('.question-block');
        
        questionBlocks.forEach((block, index) => {
            const questionNumber = index + 1;
            const questionText = block.querySelector(`#questionText${questionNumber}`).value;
            
            // 获取正确选项
            let correctOption = null;
            try {
                correctOption = block.querySelector(`input[name="correctOption${questionNumber}"]:checked`).value;
            } catch (error) {
                alert(`问题 ${questionNumber} 请选择一个正确选项！`);
                submitBtn.disabled = false;
                submitBtn.innerHTML = originalBtnText;
                return;
            }
            
            const options = [];
            const optionLabels = ['A', 'B', 'C', 'D'];
            
            optionLabels.forEach(label => {
                const optionText = block.querySelector(`#option${label}${questionNumber}`).value;
                options.push({
                    label: label,
                    text: optionText,
                    is_correct: label === correctOption
                });
            });
            
            questions.push({
                text: questionText,
                options: options
            });
        });
        
        const quizData = {
            title: quizTitle,
            created_by: createdBy,
            question_time_limit: parseInt(questionTimeLimit),
            point_system: pointSystem,
            questions: questions
        };
        
        // 发送数据到服务器
        const socket = io();
        
        // 添加错误处理
        socket.on('connect_error', function(error) {
            console.error('Socket连接错误:', error);
            alert('连接服务器失败，请刷新页面重试。');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
        });
        
        // 添加事件监听器
        socket.on('quiz_created', function(data) {
            console.log('游戏创建成功，数据:', data);
            const quizCode = data.quiz_code;
            window.location.href = `/host/${quizCode}`;
        });
        
        socket.on('error', function(error) {
            console.error('服务器错误:', error);
            alert('创建游戏失败: ' + (error.message || '未知错误'));
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
        });
        
        // 发送创建请求
        try {
            socket.emit('create_quiz', quizData);
        } catch (error) {
            console.error('发送创建请求失败:', error);
            alert('创建游戏请求发送失败，请刷新页面重试。');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalBtnText;
        }
    });
});