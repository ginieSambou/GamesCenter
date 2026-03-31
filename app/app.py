import eventlet
eventlet.monkey_patch()

import os
import random
import json
import redis
from flask import Flask, render_template, request, jsonify, session
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'game_secret_key'

# Configuration de la base de données (PostgreSQL dans Docker)
database_url = os.getenv('DATABASE_URL', 'postgresql://gameuser:gamepassword@db:5432/gamedb')
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Redis pour le broker SocketIO ET le stockage d'état partagé
redis_url = os.getenv('REDIS_URL', 'redis://redis:6379/0')
socketio = SocketIO(app, cors_allowed_origins="*", message_queue=redis_url)

# Client Redis avec gestion de retry et timeout
r = redis.from_url(
    redis_url, 
    decode_responses=True, 
    socket_timeout=5, 
    socket_connect_timeout=5,
    retry_on_timeout=True
)

# Modèle de score pour la base de données
class GameScore(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), nullable=False)
    game_type = db.Column(db.String(20), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'username': self.username,
            'game_type': self.game_type,
            'score': self.score,
            'date': self.date.strftime('%Y-%m-%d %H:%M:%S')
        }

# Initialisation de la base de données
with app.app_context():
    db.create_all()

# --- Fonctions d'état Redis ---
def get_room_state(room):
    try:
        data = r.get(f"room:{room}")
        return json.loads(data) if data else None
    except Exception as e:
        print(f"Redis GET error: {e}")
        return None

def set_room_state(room, state):
    try:
        r.set(f"room:{room}", json.dumps(state))
    except Exception as e:
        print(f"Redis SET error: {e}")

def init_game_state(game_type):
    state = {
        'game_type': game_type,
        'status': 'playing',
        'players': [],
        'current_turn_idx': 0
    }
    
    if game_type == 'pendu':
        word = random.choice(['PYTHON', 'FLASK', 'DOCKER', 'RESEAU', 'DATABASE', 'CONTAINER', 'SOCKET'])
        state.update({
            'word': word,
            'guessed': [],
            'attempts_left': 6
        })
    elif game_type == 'motus':
        word = random.choice(['FLASK', 'DOCKER', 'CODAGE', 'PYTHON', 'RESSEAU', 'BOTTLE']) # 6 letters
        state.update({
            'word': word,
            'guesses': [],
            'max_attempts': 6
        })
    elif game_type == 'devine':
        state.update({
            'target': random.randint(1, 100),
            'attempts': 0
        })
    return state

# --- Routes Flask ---
@app.route('/')
def index():
    instance_name = os.getenv('INSTANCE_NAME', 'Local')
    return render_template('index.html', instance_name=instance_name)

@app.route('/leaderboard')
def leaderboard():
    scores = GameScore.query.order_by(GameScore.score.desc()).limit(10).all()
    return jsonify([s.to_dict() for s in scores])

# --- Events SocketIO ---
@socketio.on('join')
def on_join(data):
    username = data['username']
    room = data['room']
    game_type = data['game_type']
    
    # Stocker les infos dans la session Flask pour la déconnexion
    session['username'] = username
    session['room'] = room
    
    join_room(room)
    
    state = get_room_state(room)
    if not state:
        state = init_game_state(game_type)
    
    if username not in state['players']:
        state['players'].append(username)
    
    set_room_state(room, state)
    
    print(f"[JOIN] User {username} joined room {room}. Total players: {len(state['players'])}")
    
    socketio.emit('status', {'msg': f'{username} a rejoint la partie !', 'players': state['players']}, room=room)
    socketio.emit('game_state', state, room=room)

@socketio.on('leave')
def on_leave(data):
    username = data['username']
    room = data['room']
    handle_player_departure(username, room)

@socketio.on('disconnect')
def on_disconnect():
    username = session.get('username')
    room = session.get('room')
    if username and room:
        handle_player_departure(username, room)

def handle_player_departure(username, room):
    leave_room(room)
    state = get_room_state(room)
    
    if state:
        if username in state['players']:
            state['players'].remove(username)
            print(f"[LEAVE] User {username} left room {room}. Remaining: {len(state['players'])}")
            
            # Si un joueur quitte, on informe les autres et on ferme la salle
            # conformément à la demande: "si joueur 1 quitte, joueur 2 quitte automatiquement"
            socketio.emit('room_closed', {
                'msg': f"La partie est terminée car {username} a quitté la salle."
            }, room=room)
            
            # On supprime l'état de la salle dans Redis
            r.delete(f"room:{room}")
        
    session.pop('username', None)
    session.pop('room', None)

@socketio.on('guess')
def on_guess(data):
    room = data['room']
    username = data['username']
    guess = data.get('guess', '').upper()
    
    state = get_room_state(room)
    if not state or state['status'] != 'playing':
        return

    # Vérification du nombre de joueurs pour commencer
    if len(state['players']) < 2:
        emit('hint', {'msg': "Attendez qu'un deuxième joueur rejoigne la salle !"}, room=request.sid)
        return

    # Vérification du tour
    current_player = state['players'][state['current_turn_idx']]
    if username != current_player:
        emit('hint', {'msg': f"Ce n'est pas ton tour, c'est au tour de {current_player} !"}, room=request.sid)
        return

    print(f"[GUESS] Room {room} | User {username} guessed: {guess}")
    valid_move = False

    # Logique spécifique par jeu
    if state['game_type'] == 'pendu':
        if guess and guess not in state['guessed'] and len(guess) == 1:
            state['guessed'].append(guess)
            if guess not in state['word']:
                state['attempts_left'] -= 1
            
            won = all(c in state['guessed'] for c in state['word'])
            if won:
                state['status'] = 'won'
                save_score(username, 'pendu', 100 + state['attempts_left'] * 10)
            elif state['attempts_left'] <= 0:
                state['status'] = 'lost'
            valid_move = True

    elif state['game_type'] == 'motus':
        guess = guess.strip()
        if len(guess) == len(state['word']):
            state['guesses'].append(guess)
            if guess == state['word']:
                state['status'] = 'won'
                save_score(username, 'motus', 200 - len(state['guesses']) * 20)
            elif len(state['guesses']) >= state['max_attempts']:
                state['status'] = 'lost'
            valid_move = True
        else:
            emit('hint', {'msg': f'Le mot doit faire {len(state["word"])} lettres !'}, room=request.sid)

    elif state['game_type'] == 'devine':
        try:
            val = int(guess)
            state['attempts'] += 1
            if val == state['target']:
                state['status'] = 'won'
                save_score(username, 'devine', max(10, 100 - state['attempts'] * 5))
            elif val < state['target']:
                socketio.emit('hint', {'msg': f'{username} dit {val} : C\'est plus !'}, room=room)
            else:
                socketio.emit('hint', {'msg': f'{username} dit {val} : C\'est moins !'}, room=room)
            valid_move = True
        except ValueError:
            emit('hint', {'msg': "Entrez un nombre valide !"}, room=request.sid)

    # Si le coup est valide, on passe au joueur suivant
    if valid_move and state['status'] == 'playing':
        state['current_turn_idx'] = (state['current_turn_idx'] + 1) % len(state['players'])
        print(f"[TURN] Next turn index: {state['current_turn_idx']} (Player: {state['players'][state['current_turn_idx']]})")

    set_room_state(room, state)
    socketio.emit('game_state', state, room=room)

def save_score(username, game_type, score):
    try:
        new_score = GameScore(username=username, game_type=game_type, score=score)
        db.session.add(new_score)
        db.session.commit()
    except Exception as e:
        print(f"Error saving score: {e}")

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000)
