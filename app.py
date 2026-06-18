import os
import json
import logging
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, g
from flask_socketio import SocketIO, emit, join_room, leave_room
from dotenv import load_dotenv

from database import get_db, init_db, close_connection
from models import UserModel, GameModel, UNIT_TYPES, ACHIEVEMENT_TYPES

# Load environment variables
load_dotenv()

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("chrono_dominion")

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'chrono_dominion_secret_fallback_99182')
app.jinja_env.globals.update(json_loads=json.loads, str=str)

# Setup SocketIO
# We use threading/eventlet fallback. logger=True and engineio_logger=True helps in debugging.
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=None)

# Register database teardown
app.teardown_appcontext(close_connection)

# Initial database check and seed
@app.before_request
def setup_on_startup():
    db_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chrono_dominion.db')
    if not os.path.exists(db_file):
        logger.info("Database file not found. Initializing database schema...")
        init_db(app)
        # Import inside function to avoid circular import issues
        from seed import seed_data
        seed_data()

# ----------------- Auth Decorator -----------------
def login_required(f):
    import functools
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        g.user = UserModel.get_by_id(session['user_id'])
        if not g.user:
            session.clear()
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ----------------- Routes -----------------

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = UserModel.authenticate(username, password)
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            error = "Invalid username or password."
            
    return render_template('login.html', error=error)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        email = request.form.get('email', '').strip()
        
        if not username or not password:
            error = "Username and password are required."
        elif len(username) < 3:
            error = "Username must be at least 3 characters."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        else:
            user_id = UserModel.create(username, password, email)
            if user_id:
                session['user_id'] = user_id
                session['username'] = username
                return redirect(url_for('dashboard'))
            else:
                error = "Username already exists."
                
    return render_template('register.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/password_reset', methods=['GET', 'POST'])
def password_reset():
    # Simple simulated password reset flow
    message = None
    if request.method == 'POST':
        email = request.form.get('email', '')
        # Simulated reset
        message = "If that email exists in our records, a reset link has been sent."
    return render_template('password_reset.html', message=message)

@app.route('/dashboard')
@login_required
def dashboard():
    # Fetch active and finished games
    user_games = GameModel.get_user_games(g.user['id'])
    active_games = [g for g in user_games if g['status'] == 'active']
    waiting_games = [g for g in user_games if g['status'] == 'waiting']
    finished_games = [g for g in user_games if g['status'] == 'finished']
    
    # Leaderboard
    leaderboard = GameModel.get_leaderboard()
    
    # Achievements
    achievements = get_db().execute(
        "SELECT * FROM achievements WHERE user_id = ?", (g.user['id'],)
    ).fetchall()
    
    # Friends
    friends = get_db().execute(
        """SELECT f.*, u.username, u.xp, u.title FROM friends f
        JOIN users u ON (f.friend_id = u.id AND f.user_id = ?) OR (f.user_id = u.id AND f.friend_id = ?)""",
        (g.user['id'], g.user['id'])
    ).fetchall()
    
    # Notifications
    notifications = get_db().execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 10", 
        (g.user['id'],)
    ).fetchall()
    
    return render_template(
        'dashboard.html', 
        user=g.user, 
        active_games=active_games,
        waiting_games=waiting_games,
        finished_games=finished_games,
        leaderboard=leaderboard,
        achievements=achievements,
        friends=friends,
        notifications=notifications,
        achievement_types=ACHIEVEMENT_TYPES
    )

@app.route('/profile/<int:user_id>')
@login_required
def profile(user_id):
    user = UserModel.get_by_id(user_id)
    if not user:
        return "User not found", 404
        
    achievements = get_db().execute(
        "SELECT * FROM achievements WHERE user_id = ?", (user_id,)
    ).fetchall()
    
    history = GameModel.get_user_games(user_id)
    finished_history = [gh for gh in history if gh['status'] == 'finished']
    
    return render_template(
        'profile.html', 
        user=user, 
        achievements=achievements, 
        finished_history=finished_history,
        achievement_types=ACHIEVEMENT_TYPES
    )

@app.route('/admin')
@login_required
def admin_dashboard():
    # Simplistic admin security validation
    if g.user['username'] != 'Chronos_Commander':
        return "Access denied. Admin rights required.", 403
        
    stats = GameModel.get_admin_stats()
    return render_template('admin.html', stats=stats)

# ----------------- Game REST APIs -----------------

@app.route('/game/create', methods=['POST'])
@login_required
def create_game():
    game_name = request.form.get('name', 'Chrono Match')
    is_ai = request.form.get('play_mode') == 'ai'
    difficulty = request.form.get('difficulty', 'medium')
    
    game_id = GameModel.create(
        name=game_name,
        creator_id=g.user['id'],
        player2_id=None,
        player2_is_ai=is_ai,
        difficulty=difficulty
    )
    return redirect(url_for('play_game', game_id=game_id))

@app.route('/game/join/<int:game_id>', methods=['POST'])
@login_required
def join_game(game_id):
    success = GameModel.join_game(game_id, g.user['id'])
    if success:
        # Notify creator that player has joined
        game = GameModel.get_game(game_id)
        get_db().execute(
            "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
            (game['creator_id'], f"Commander {g.user['username']} has joined your lobby '{game['name']}'!")
        )
        get_db().commit()
        
        # Trigger real-time lobby join via websocket
        socketio.emit('lobby_update', {"game_id": game_id}, room=f"game_{game_id}")
        return redirect(url_for('play_game', game_id=game_id))
    return "Lobby is full or active.", 400

@app.route('/game/<int:game_id>')
@login_required
def play_game(game_id):
    game = GameModel.get_game(game_id)
    if not game:
        return "Game not found", 404
        
    # Check if participant or spectator
    is_player = (g.user['id'] == game['player1_id'] or g.user['id'] == game['player2_id'])
    
    board = json.loads(game['board_state'])
    timeline = json.loads(game['timeline_state'])
    
    # Retrieve timeline events log
    history_events = get_db().execute(
        "SELECT * FROM timeline_events WHERE game_id = ? ORDER BY turn ASC, id ASC", (game_id,)
    ).fetchall()
    
    p2_username = "AI"
    if not game['player2_is_ai'] and game['player2_id']:
        p2_user = UserModel.get_by_id(game['player2_id'])
        if p2_user:
            p2_username = p2_user['username']
            
    p1_user = UserModel.get_by_id(game['player1_id'])
    p1_username = p1_user['username'] if p1_user else "Unknown"

    return render_template(
        'game.html', 
        game=game, 
        board=board,
        timeline=timeline,
        history_events=history_events,
        is_player=is_player,
        p1_username=p1_username,
        p2_username=p2_username,
        unit_types=UNIT_TYPES,
        user=g.user
    )

@app.route('/game/<int:game_id>/action', methods=['POST'])
@login_required
def game_action(game_id):
    actions = request.json.get('actions', [])
    res = GameModel.execute_turn_actions(game_id, g.user['id'], actions)
    
    if "error" in res:
        return jsonify(res), 400
        
    # Trigger websocket reload for other player or spectators
    socketio.emit('turn_update', {
        "game_id": game_id,
        "results": res['results'],
        "status": res['status'],
        "winner_id": res['winner_id'],
        "current_turn": res['current_turn']
    }, room=f"game_{game_id}")
    
    return jsonify(res)

# Friend actions API
@app.route('/friends/add', methods=['POST'])
@login_required
def add_friend():
    friend_name = request.form.get('username')
    friend = get_db().execute("SELECT * FROM users WHERE username = ?", (friend_name,)).fetchone()
    if not friend:
        return redirect(url_for('dashboard'))
        
    if friend['id'] == g.user['id']:
        return redirect(url_for('dashboard'))
        
    # Add record
    try:
        execute_db(
            "INSERT INTO friends (user_id, friend_id, status) VALUES (?, ?, 'pending')",
            (g.user['id'], friend['id'])
        )
        execute_db(
            "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
            (friend['id'], f"Commander {g.user['username']} sent you a friend request.")
        )
    except Exception as e:
        logger.error(f"Error adding friend: {e}")
        
    return redirect(url_for('dashboard'))

@app.route('/friends/accept/<int:friend_id>', methods=['POST'])
@login_required
def accept_friend(friend_id):
    execute_db(
        "UPDATE friends SET status = 'accepted' WHERE (user_id = ? AND friend_id = ?) OR (user_id = ? AND friend_id = ?)",
        (friend_id, g.user['id'], g.user['id'], friend_id)
    )
    execute_db(
        "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
        (friend_id, f"Commander {g.user['username']} accepted your friend request!")
    )
    return redirect(url_for('dashboard'))

# ----------------- SocketIO Handlers -----------------

active_connections = {}
matchmaking_queue = []

@socketio.on('connect')
def handle_connect():
    # Simple mapping of socket session with user ID
    user_id = session.get('user_id')
    if user_id:
        active_connections[user_id] = request.sid
        logger.info(f"Socket connected: User {user_id} with Sid {request.sid}")

@socketio.on('join_game_room')
def on_join_room(data):
    game_id = data.get('game_id')
    room = f"game_{game_id}"
    join_room(room)
    logger.info(f"Socket joined room {room}")

@socketio.on('join_matchmaking')
def handle_matchmaking(data):
    user_id = session.get('user_id')
    if not user_id:
        return
        
    if user_id not in matchmaking_queue:
        matchmaking_queue.append(user_id)
        logger.info(f"User {user_id} joined matchmaking queue.")
        
    # Attempt match
    if len(matchmaking_queue) >= 2:
        p1 = matchmaking_queue.pop(0)
        p2 = matchmaking_queue.pop(0)
        
        # Create game
        game_id = GameModel.create(
            name=f"Chronos Duel: {UserModel.get_by_id(p1)['username']} vs {UserModel.get_by_id(p2)['username']}",
            creator_id=p1,
            player2_id=p2,
            player2_is_ai=False
        )
        
        # Notify both players
        p1_sid = active_connections.get(p1)
        p2_sid = active_connections.get(p2)
        
        url = url_for('play_game', game_id=game_id)
        
        if p1_sid:
            emit('match_found', {"url": url}, room=p1_sid)
        if p2_sid:
            emit('match_found', {"url": url}, room=p2_sid)

@socketio.on('cancel_matchmaking')
def cancel_matchmaking(data):
    user_id = session.get('user_id')
    if user_id in matchmaking_queue:
        matchmaking_queue.remove(user_id)
        logger.info(f"User {user_id} left matchmaking queue.")

@socketio.on('send_game_invite')
def send_game_invite(data):
    user_id = session.get('user_id')
    friend_id = int(data.get('friend_id'))
    
    # Create a waiting lobby
    game_id = GameModel.create(
        name=f"Chrono Clash: {UserModel.get_by_id(user_id)['username']}'s invite",
        creator_id=user_id,
        player2_is_ai=False
    )
    
    # Notify friend via socket if online
    friend_sid = active_connections.get(friend_id)
    invite_url = url_for('play_game', game_id=game_id)
    join_url = url_for('join_game', game_id=game_id)
    
    # Insert notification database record
    execute_db(
        "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
        (friend_id, f"Commander {session.get('username')} invited you to a match!")
    )
    
    if friend_sid:
        emit('game_invite', {
            "inviter": session.get('username'),
            "invite_url": invite_url,
            "join_url": join_url,
            "game_id": game_id
        }, room=friend_sid)
        
    # Return game URL back to inviter
    emit('invite_sent', {"url": invite_url})

# Start application server
if __name__ == "__main__":
    port = int(os.getenv('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, debug=True)
