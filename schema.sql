-- Database Schema for Chrono Dominion

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    email TEXT,
    xp INTEGER DEFAULT 0,
    title TEXT DEFAULT 'Rift Initiate',
    cosmetics TEXT DEFAULT '{}',
    wins INTEGER DEFAULT 0,
    losses INTEGER DEFAULT 0,
    matches_played INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS friends (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    friend_id INTEGER NOT NULL,
    status TEXT NOT NULL, -- 'pending', 'accepted'
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(friend_id) REFERENCES users(id),
    UNIQUE(user_id, friend_id)
);

CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    creator_id INTEGER NOT NULL,
    player1_id INTEGER NOT NULL,
    player2_id INTEGER, -- NULL if waiting for player 2 in multiplayer
    player2_is_ai BOOLEAN DEFAULT 0,
    difficulty TEXT DEFAULT 'medium', -- 'easy', 'medium', 'hard', 'nightmare'
    status TEXT DEFAULT 'waiting', -- 'waiting', 'active', 'finished'
    current_turn INTEGER DEFAULT 1,
    active_player_id INTEGER,
    board_state TEXT NOT NULL, -- JSON string representing the grid and units
    timeline_state TEXT NOT NULL, -- JSON string representing timeline splits and rewinds
    history TEXT NOT NULL, -- JSON string representing action history for rewinds
    winner_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(creator_id) REFERENCES users(id),
    FOREIGN KEY(player1_id) REFERENCES users(id),
    FOREIGN KEY(player2_id) REFERENCES users(id),
    FOREIGN KEY(active_player_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    type TEXT NOT NULL, -- 'Time Conqueror', 'Chrono Master', 'Rift Breaker', etc.
    unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id),
    UNIQUE(user_id, type)
);

CREATE TABLE IF NOT EXISTS timeline_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    turn INTEGER NOT NULL,
    action_type TEXT NOT NULL, -- 'move', 'attack', 'rewind', 'future_vision', 'timeline_split', 'temporal_strike'
    player_id INTEGER NOT NULL,
    details TEXT NOT NULL, -- JSON string representing targets, units, coordinates
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(game_id) REFERENCES games(id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    is_read BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
);
