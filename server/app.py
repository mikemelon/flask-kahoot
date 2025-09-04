import eventlet

# 配置eventlet作为异步处理的后端
eventlet.monkey_patch()

from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_socketio import SocketIO, join_room, leave_room, emit
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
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

# 数据库模型定义
class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(6), unique=True, nullable=False)
    title = db.Column(db.String(100), nullable=False)
    created_by = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_completed = db.Column(db.Boolean, default=False, nullable=False)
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
    answer_records = db.relationship('AnswerRecord', backref='participant', lazy=True, cascade="all, delete-orphan")

class AnswerRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.Integer, db.ForeignKey('participant.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey('option.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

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
    
    # 查找quiz
    quiz = Quiz.query.filter_by(code=quiz_code).first()
    if not quiz:
        emit('quiz_not_found', {'error': 'Quiz not found'})
        return
    
    # 加入房间
    join_room(quiz_code)
    
    # 如果是参与者，添加到数据库
    if role == 'participant':
        # 检查是否已经存在同名参与者
        existing_participant = Participant.query.filter_by(name=participant_name, quiz_id=quiz.id).first()
        if existing_participant:
            participant = existing_participant
        else:
            participant = Participant(name=participant_name, quiz_id=quiz.id)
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
    title = data.get('title')
    created_by = data.get('created_by')
    questions_data = data.get('questions', [])
    question_time_limit = data.get('question_time_limit', 30)  # 默认30秒
    point_system = data.get('point_system', 'fixed')  # 默认固定分值
    
    # 生成唯一的quiz代码
    code = generate_quiz_code()
    
    # 创建quiz
    quiz = Quiz(
        code=code, 
        title=title, 
        created_by=created_by,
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
    if quiz_code in active_quizzes:
        active_quizzes[quiz_code]['is_active'] = True
        active_quizzes[quiz_code]['current_question_index'] = 0
        print(f'更新游戏状态: 游戏已激活，当前问题索引: 0')
    else:
        print(f'警告: 游戏代码 {quiz_code} 不在活跃游戏列表中')
    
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

# 启动应用
if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)