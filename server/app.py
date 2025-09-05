import eventlet

# 配置eventlet作为异步处理的后端
eventlet.monkey_patch()

from flask import Flask, render_template, request, redirect, url_for, jsonify, flash, make_response
from flask_socketio import SocketIO, join_room, leave_room, emit
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import random
import string
import os
from datetime import datetime

# 创建Flask应用实例
app = Flask(__name__, template_folder='../client/templates', static_folder='../client/static')
app.config['SECRET_KEY'] = ''.join(random.choices(string.ascii_letters + string.digits, k=24))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 初始化扩展
CORS(app)
db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# 用户模型
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), default='user', nullable=False)  # user, teacher, admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_quizzes = db.relationship('Quiz', backref='creator', lazy=True)
    participations = db.relationship('Participation', backref='user', lazy=True)
    
    def __repr__(self):
        return f"<User {self.username}>"

# 参与关系模型 - 记录用户参加的游戏
class Participation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    score = db.Column(db.Integer, default=0, nullable=False)
    completed_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    correct_answers = db.Column(db.Integer, default=0, nullable=False)
    total_answers = db.Column(db.Integer, default=0, nullable=False)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'quiz_id', name='_user_quiz_uc'),)

# 数据库模型定义
# 用户加载器函数
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(6), unique=True, nullable=False)
    title = db.Column(db.String(100), nullable=False)
    created_by = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_completed = db.Column(db.Boolean, default=False, nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    question_time_limit = db.Column(db.Integer, default=30, nullable=False)  # 每题限时(秒)
    point_system = db.Column(db.String(20), default='fixed', nullable=False)  # 计分方式
    questions = db.relationship('Question', backref='quiz', lazy=True, cascade="all, delete-orphan")
    participants = db.relationship('Participant', backref='quiz', lazy=True, cascade="all, delete-orphan")
    answer_records = db.relationship('AnswerRecord', backref='quiz', lazy=True, cascade="all, delete-orphan")

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(500), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    options = db.relationship('Option', backref='question', lazy=True, cascade="all, delete-orphan")
    answer_records = db.relationship('AnswerRecord', backref='question', lazy=True, cascade="all, delete-orphan")

class Option(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(200), nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    answer_records = db.relationship('AnswerRecord', backref='option', lazy=True, cascade="all, delete-orphan")

class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, default=0, nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    answer_records = db.relationship('AnswerRecord', backref='participant', lazy=True, cascade="all, delete-orphan")
    user = db.relationship('User', backref=db.backref('quiz_participants', lazy=True))

class AnswerRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.Integer, db.ForeignKey('participant.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey('option.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

# 用户认证路由
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirmPassword']
        role = request.form.get('role', 'student')  # 默认学生角色
        
        # 表单验证
        if password != confirm_password:
            return jsonify({'success': False, 'message': '两次输入的密码不一致'})
        
        if len(password) < 8 or not any(char.isalpha() for char in password) or not any(char.isdigit() for char in password):
            return jsonify({'success': False, 'message': '密码长度至少8位，必须包含字母和数字'})
        
        # 检查用户名和邮箱是否已存在
        user_exists = User.query.filter((User.username == username) | (User.email == email)).first()
        if user_exists:
            return jsonify({'success': False, 'message': '用户名或邮箱已被使用'})
        
        # 哈希密码
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        # 创建新用户
        new_user = User(username=username, email=email, password=hashed_password, role=role)
        db.session.add(new_user)
        db.session.commit()
        
        # 注册成功后重定向到登录页面，并显示成功消息
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            next_page = request.args.get('next')
            return jsonify({'success': True, 'redirect': next_page or url_for('index')})
        else:
            return jsonify({'success': False, 'message': '用户名或密码错误'})
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('index'))

# 管理员/教师功能路由
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role not in ['teacher', 'admin']:
        return redirect(url_for('home'))
    
    # 获取所有用户的统计数据
    users = User.query.all()
    
    # 计算每个用户的竞赛次数、答题准确率、总成绩和平均成绩
    user_stats = []
    for user in users:
        participations = Participation.query.filter_by(user_id=user.id).all()
        total_quizzes = len(participations)
        
        if total_quizzes > 0:
            total_score = sum(p.score for p in participations)
            total_correct = sum(p.correct_answers for p in participations)
            total_answers = sum(p.total_answers for p in participations)
            accuracy = (total_correct / total_answers) * 100 if total_answers > 0 else 0
            avg_score = total_score / total_quizzes
        else:
            total_score = 0
            avg_score = 0
            accuracy = 0
            total_correct = 0
            total_answers = 0
        
        user_stats.append({
            'id': user.id,
            'username': user.username,
            'role': user.role,
            'total_quizzes': total_quizzes,
            'total_score': total_score,
            'avg_score': avg_score,
            'accuracy': accuracy,
            'created_quizzes': len(user.created_quizzes)
        })
    
    # 按不同指标排序
    user_stats_sorted = {
        'by_quizzes': sorted(user_stats, key=lambda x: x['total_quizzes'], reverse=True),
        'by_accuracy': sorted(user_stats, key=lambda x: x['accuracy'], reverse=True),
        'by_total_score': sorted(user_stats, key=lambda x: x['total_score'], reverse=True),
        'by_avg_score': sorted(user_stats, key=lambda x: x['avg_score'], reverse=True)
    }
    
    # 获取所有quiz用于显示在管理页面
    quizzes = Quiz.query.order_by(Quiz.created_at.desc()).all()
    
    return render_template('admin/dashboard.html', user_stats=user_stats_sorted, current_user=current_user, quizzes=quizzes)

# 创建数据库表
with app.app_context():
    db.create_all()

# 游戏状态管理
active_quizzes = {}

# 生成6位字母数字的游戏代码
def generate_quiz_code():
    while True:
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        if not Quiz.query.filter_by(code=code).first():
            return code

# Socket.IO事件处理
@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

@socketio.on('join_quiz')
def handle_join_quiz(data):
    quiz_code = data.get('quiz_code')
    participant_name = data.get('participant_name')
    role = data.get('role')
    user_id = data.get('user_id')  # 获取用户ID（如果已登录）
    
    # 查找quiz
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        emit('quiz_not_found', {'error': 'Quiz not found'})
        return
    
    # 加入房间
    join_room(quiz_code)
    
    # 如果是参与者，添加到数据库
    if role == 'participant':
        participant = None
        
        # 如果用户已登录，优先查找关联用户ID的参与者
        if user_id:
            participant = Participant.query.filter_by(user_id=user_id, quiz_id=quiz.id).first()
        
        # 如果没有找到关联用户ID的参与者，检查是否存在同名参与者
        if not participant:
            participant = Participant.query.filter_by(name=participant_name, quiz_id=quiz.id).first()
            # 如果找到同名参与者且用户已登录，关联用户ID
            if participant and user_id:
                participant.user_id = user_id
                db.session.commit()
        
        # 如果以上都没有，创建新的参与者
        if not participant:
            participant = Participant(name=participant_name, quiz_id=quiz.id, user_id=user_id)
            db.session.add(participant)
            db.session.commit()
        
        # 通知主持人有新参与者加入
        emit('participant_joined', {
            'participant_id': participant.id,
            'participant_name': participant.name,
            'score': participant.score
        }, room=quiz_code, include_self=False)
        
        # 通知参与者成功加入
        emit('joined_quiz', {
            'quiz_id': quiz.id,
            'quiz_title': quiz.title,
            'participant_id': participant.id
        })
    else:
        # 主持人加入
        # 只返回有效的参与者列表，确保没有重复或无效数据
        valid_participants = []
        participant_ids = set()
        
        for p in quiz.participants:
            if p.id not in participant_ids and p.name and p.name.strip():
                participant_ids.add(p.id)
                valid_participants.append({
                    'id': p.id,
                    'name': p.name,
                    'score': p.score
                })
        
        emit('host_joined', {
            'quiz_id': quiz.id,
            'quiz_title': quiz.title,
            'participants': valid_participants
        })

@socketio.on('create_quiz')
def handle_create_quiz(data):
    # 检查用户是否已登录，只有登录用户才能创建游戏
    if not current_user.is_authenticated:
        emit('error', {'message': '请先登录才能创建游戏'})
        return
    
    title = data.get('title')
    created_by = current_user.username  # 使用登录用户的用户名
    questions_data = data.get('questions', [])
    question_time_limit = data.get('question_time_limit', 30)  # 默认30秒
    point_system = data.get('point_system', 'fixed')  # 默认固定分值
    
    # 生成唯一的quiz代码
    code = generate_quiz_code()
    
    # 用户已登录，获取用户ID
    creator_id = current_user.id
    
    # 创建quiz
    quiz = Quiz(
        code=code, 
        title=title, 
        created_by=created_by,
        creator_id=creator_id,
        question_time_limit=question_time_limit,
        point_system=point_system
    )
    db.session.add(quiz)
    db.session.flush()  # 获取quiz.id但不提交
    
    # 添加问题和选项
    for q_data in questions_data:
        question = Question(text=q_data['text'], quiz_id=quiz.id)
        db.session.add(question)
        db.session.flush()  # 获取question.id
        
        for o_data in q_data['options']:
            option = Option(text=o_data['text'], is_correct=o_data['is_correct'], question_id=question.id)
            db.session.add(option)
    
    db.session.commit()
    
    # 初始化游戏状态
    active_quizzes[code] = {
        'current_question_index': 0,
        'is_active': False
    }
    
    emit('quiz_created', {
        'quiz_id': quiz.id,
        'quiz_code': code,
        'quiz_title': title
    })

@socketio.on('start_quiz')
def handle_start_quiz(data):
    quiz_code = data.get('quiz_code')
    print(f'处理开始游戏请求，游戏代码: {quiz_code}')
    
    # 更新游戏状态
    if quiz_code not in active_quizzes:
        # 如果游戏代码不在活跃游戏列表中，初始化它
        print(f'初始化游戏状态: 游戏代码 {quiz_code}')
        active_quizzes[quiz_code] = {
            'current_question_index': 0,
            'is_active': True
        }
    else:
        # 如果已存在，更新状态
        active_quizzes[quiz_code]['is_active'] = True
        active_quizzes[quiz_code]['current_question_index'] = 0
        print(f'更新游戏状态: 游戏已激活，当前问题索引: 0')
    
    # 获取第一个问题
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        print(f'错误: 未找到游戏代码为 {quiz_code} 的游戏')
        emit('quiz_error', {'error': 'Quiz not found'})
        return
    
    if not quiz.questions:
        print(f'错误: 游戏 {quiz_code} 没有问题')
        emit('quiz_error', {'error': 'Quiz has no questions'})
        return
    
    first_question = quiz.questions[0]
    print(f'找到第一个问题: {first_question.text[:30]}...')
    
    # 广播开始游戏和第一个问题
    print(f'广播quiz_started事件到房间: {quiz_code}')
    emit('quiz_started', {
        'quiz_code': quiz_code,
        'quiz_title': quiz.title
    }, room=quiz_code)
    
    print(f'广播new_question事件到房间: {quiz_code}')
    emit('new_question', {
        'question_id': first_question.id,
        'question_text': first_question.text,
        'options': [{
            'id': option.id,
            'text': option.text
        } for option in first_question.options],
        'question_number': 1,
        'total_questions': len(quiz.questions)
    }, room=quiz_code)
    print('游戏开始事件广播完成')

@socketio.on('submit_answer')
def handle_submit_answer(data):
    quiz_code = data.get('quiz_code')
    participant_id = data.get('participant_id')
    question_id = data.get('question_id')
    option_id = data.get('option_id')
    
    # 查找参与者和选项
    participant = Participant.query.get(participant_id)
    option = Option.query.get(option_id)
    question = Question.query.get(question_id)
    quiz = Quiz.query.get(question.quiz_id)
    
    if not participant or not option or not question or not quiz:
        emit('answer_error', {'error': 'Invalid participant, option, question, or quiz'})
        return
    
    # 检查答案是否正确
    is_correct = option.is_correct
    
    # 更新分数
    if is_correct:
        participant.score += 10
        db.session.commit()
    
    # 创建答案记录
    answer_record = AnswerRecord(
        participant_id=participant.id,
        question_id=question.id,
        option_id=option.id,
        quiz_id=quiz.id,
        is_correct=is_correct
    )
    db.session.add(answer_record)
    db.session.commit()
    
    # 记录答案并通知主持人
    emit('answer_submitted', {
        'participant_id': participant.id,
        'participant_name': participant.name,
        'question_id': question_id,
        'option_id': option_id,
        'is_correct': is_correct,
        'new_score': participant.score
    }, room=quiz_code, include_self=False)
    
    # 通知参与者答案结果
    emit('answer_result', {
        'is_correct': is_correct,
        'correct_option_id': next(opt.id for opt in option.question.options if opt.is_correct),
        'new_score': participant.score
    })

@socketio.on('next_question')
def handle_next_question(data):
    quiz_code = data.get('quiz_code')
    
    # 更新当前问题索引
    if quiz_code not in active_quizzes:
        emit('quiz_error', {'error': 'Quiz not active'})
        return
    
    # 查找quiz
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        emit('quiz_error', {'error': 'Quiz not found'})
        return
    
    # 计算下一个问题索引
    current_index = active_quizzes[quiz_code]['current_question_index']
    next_index = current_index + 1
    
    if next_index >= len(quiz.questions):
        # 游戏结束，标记quiz为已完成
        quiz.is_completed = True
        db.session.commit()
        
        # 发送排行榜
        emit('quiz_over', {
            'leaderboard': sorted(
                [{
                    'id': p.id,
                    'name': p.name,
                    'score': p.score
                } for p in quiz.participants],
                key=lambda x: x['score'],
                reverse=True
            )
        }, room=quiz_code)
        active_quizzes.pop(quiz_code, None)
    else:
        # 显示下一个问题
        active_quizzes[quiz_code]['current_question_index'] = next_index
        next_question = quiz.questions[next_index]
        
        emit('new_question', {
            'question_id': next_question.id,
            'question_text': next_question.text,
            'options': [{
                'id': option.id,
                'text': option.text
            } for option in next_question.options],
            'question_number': next_index + 1,
            'total_questions': len(quiz.questions)
        }, room=quiz_code)

# Flask路由
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/create')
@login_required
def create_quiz_page():
    return render_template('create.html')

@app.route('/join')
def join_quiz_page():
    return render_template('join.html')

@app.route('/statistics')
def statistics_page():
    return render_template('statistics.html')

@app.route('/quiz/<quiz_code>')
def quiz_page(quiz_code):
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        return 'Quiz not found', 404
    return render_template('quiz.html', quiz_code=quiz_code)

@app.route('/host/<quiz_code>')
def host_quiz_page(quiz_code):
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        return 'Quiz not found', 404
    return render_template('host.html', quiz_code=quiz_code)

@app.route('/api/quiz/<quiz_code>', methods=['GET'])
def get_quiz_info(quiz_code):
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        return jsonify({'error': 'Quiz not found'}), 404
    
    return jsonify({
        'id': quiz.id,
        'code': quiz.code,
        'title': quiz.title,
        'created_by': quiz.created_by,
        'question_count': len(quiz.questions)
    })

@app.route('/api/quizzes', methods=['GET'])
def get_quizzes():
    # 获取所有已完成的quiz
    quizzes = Quiz.query.filter_by(is_completed=True).order_by(Quiz.created_at.desc()).all()
    
    return jsonify([{
        'id': quiz.id,
        'code': quiz.code,
        'title': quiz.title,
        'created_by': quiz.created_by,
        'created_at': quiz.created_at.isoformat(),
        'participant_count': len(quiz.participants),
        'question_count': len(quiz.questions)
    } for quiz in quizzes])

@app.route('/api/quiz/<quiz_code>/statistics', methods=['GET'])
def get_quiz_statistics(quiz_code):
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        return jsonify({'error': 'Quiz not found'}), 404
    
    # 计算总体统计数据
    total_participants = len(quiz.participants)
    total_questions = len(quiz.questions)
    
    # 计算每个问题的统计数据
    question_statistics = []
    for question in quiz.questions:
        # 获取该问题的所有答案记录
        answer_records = AnswerRecord.query.filter_by(question_id=question.id).all()
        total_answers = len(answer_records)
        
        # 计算每个选项的回答次数
        option_stats = []
        correct_option_id = None
        
        for option in question.options:
            option_count = AnswerRecord.query.filter_by(option_id=option.id).count()
            option_percentage = (option_count / total_answers * 100) if total_answers > 0 else 0
            
            if option.is_correct:
                correct_option_id = option.id
            
            option_stats.append({
                'option_id': option.id,
                'option_text': option.text,
                'count': option_count,
                'percentage': round(option_percentage, 2),
                'is_correct': option.is_correct
            })
        
        # 计算该问题的正确率
        correct_answers = AnswerRecord.query.filter_by(question_id=question.id, is_correct=True).count()
        accuracy_rate = (correct_answers / total_answers * 100) if total_answers > 0 else 0
        
        question_statistics.append({
            'question_id': question.id,
            'question_text': question.text,
            'total_answers': total_answers,
            'accuracy_rate': round(accuracy_rate, 2),
            'correct_option_id': correct_option_id,
            'options': option_stats
        })
    
    # 获取排行榜数据
    leaderboard = sorted(
        [{
            'participant_id': p.id,
            'participant_name': p.name,
            'score': p.score,
            'correct_answers': AnswerRecord.query.filter_by(participant_id=p.id, is_correct=True).count(),
            'total_answers': AnswerRecord.query.filter_by(participant_id=p.id).count()
        } for p in quiz.participants],
        key=lambda x: x['score'],
        reverse=True
    )
    
    return jsonify({
        'quiz_id': quiz.id,
        'quiz_code': quiz.code,
        'quiz_title': quiz.title,
        'created_by': quiz.created_by,
        'created_at': quiz.created_at.isoformat(),
        'total_participants': total_participants,
        'total_questions': total_questions,
        'questions': question_statistics,
        'leaderboard': leaderboard
    })

@app.route('/admin/quiz/import', methods=['POST'])
@login_required
def import_quiz():
    if current_user.role not in ['admin', 'teacher']:
        flash('您没有权限导入Quiz')
        return redirect(url_for('admin_dashboard'))

    if 'quizFile' not in request.files:
        flash('请选择一个文件')
        return redirect(url_for('admin_dashboard'))

    file = request.files['quizFile']
    if file.filename == '':
        flash('请选择一个文件')
        return redirect(url_for('admin_dashboard'))

    if file and file.filename.endswith('.txt'):
        try:
            # 读取文件内容
            content = file.read().decode('utf-8')
            lines = content.strip().split('\n')
            
            # 简单的文本格式解析
            # 格式如下：
            # QUIZ_TITLE
            # QUESTION_TEXT
            # OPTION_1
            # OPTION_2
            # OPTION_3* (带*表示正确答案)
            # OPTION_4
            # 
            # QUESTION_TEXT_2
            # ...
            
            # 创建新的Quiz
            title = lines[0].strip()
            quiz_code = generate_quiz_code()
            
            new_quiz = Quiz(
                code=quiz_code,
                title=title,
                created_by=current_user.username,
                creator_id=current_user.id
            )
            db.session.add(new_quiz)
            db.session.flush()  # 获取新quiz的id
            
            question_lines = []
            for line in lines[1:]:
                line = line.strip()
                if line:
                    question_lines.append(line)
                else:
                    if len(question_lines) >= 2:
                        # 创建问题
                        question_text = question_lines[0]
                        options = question_lines[1:]
                        
                        new_question = Question(
                            text=question_text,
                            quiz_id=new_quiz.id
                        )
                        db.session.add(new_question)
                        db.session.flush()
                        
                        # 创建选项
                        for opt_text in options:
                            is_correct = False
                            if opt_text.endswith('*'):
                                opt_text = opt_text[:-1].strip()
                                is_correct = True
                            
                            new_option = Option(
                                text=opt_text,
                                is_correct=is_correct,
                                question_id=new_question.id
                            )
                            db.session.add(new_option)
                        
                        question_lines = []
            
            # 处理最后一个问题
            if len(question_lines) >= 2:
                question_text = question_lines[0]
                options = question_lines[1:]
                
                new_question = Question(
                    text=question_text,
                    quiz_id=new_quiz.id
                )
                db.session.add(new_question)
                db.session.flush()
                
                for opt_text in options:
                    is_correct = False
                    if opt_text.endswith('*'):
                        opt_text = opt_text[:-1].strip()
                        is_correct = True
                    
                    new_option = Option(
                        text=opt_text,
                        is_correct=is_correct,
                        question_id=new_question.id
                    )
                    db.session.add(new_option)
            
            db.session.commit()
            flash(f'Quiz "{title}" 导入成功！')
        except Exception as e:
            db.session.rollback()
            flash(f'导入失败：{str(e)}')
    else:
        flash('请上传.txt格式的文件')
    
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/quiz/export/<int:quiz_id>')
@login_required
def export_quiz(quiz_id):
    if current_user.role not in ['admin', 'teacher']:
        flash('您没有权限导出Quiz')
        return redirect(url_for('admin_dashboard'))

    # 获取quiz及其问题和选项
    quiz = Quiz.query.get_or_404(quiz_id)
    questions = Question.query.filter_by(quiz_id=quiz.id).all()
    
    # 构建导出内容
    content = []
    content.append(quiz.title)  # 第一行是quiz标题
    
    for question in questions:
        content.append('')  # 空行分隔问题
        content.append(question.text)  # 问题文本
        
        options = Option.query.filter_by(question_id=question.id).all()
        for option in options:
            if option.is_correct:
                content.append(f'{option.text}*')  # 正确答案带*
            else:
                content.append(option.text)  # 普通选项
    
    # 生成响应
    response = make_response('\n'.join(content))
    response.headers["Content-Disposition"] = f'attachment; filename={quiz.title.replace(" ", "_")}.txt'
    response.headers["Content-Type"] = "text/plain; charset=utf-8"
    
    return response

@app.route('/admin/quiz/start-new-instance/<int:quiz_id>')
@login_required
def start_new_quiz_instance(quiz_id):
    if current_user.role not in ['admin', 'teacher']:
        flash('您没有权限执行此操作')
        return redirect(url_for('admin_dashboard'))
    
    # 获取原始quiz
    original_quiz = Quiz.query.get_or_404(quiz_id)
    
    # 生成新的quiz代码
    new_quiz_code = generate_quiz_code()
    
    # 在标题后添加时间戳 (精确到秒)
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    new_title = f"{original_quiz.title} ({timestamp})"
    
    # 创建新的Quiz
    new_quiz = Quiz(
        code=new_quiz_code,
        title=new_title,
        created_by=current_user.username,
        creator_id=current_user.id,
        question_time_limit=original_quiz.question_time_limit,
        point_system=original_quiz.point_system,
        is_completed=False
    )
    db.session.add(new_quiz)
    db.session.flush()  # 获取new_quiz.id但不提交
    
    # 复制问题和选项
    for question in original_quiz.questions:
        new_question = Question(
            text=question.text,
            quiz_id=new_quiz.id
        )
        db.session.add(new_question)
        db.session.flush()
        
        for option in question.options:
            new_option = Option(
                text=option.text,
                is_correct=option.is_correct,
                question_id=new_question.id
            )
            db.session.add(new_option)
    
    db.session.commit()
    
    # 初始化游戏状态
    active_quizzes[new_quiz_code] = {
        'current_question_index': 0,
        'is_active': False
    }
    
    # 重定向到新游戏的主持人页面
    return redirect(url_for('host_quiz_page', quiz_code=new_quiz_code))

# 启动应用
if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)