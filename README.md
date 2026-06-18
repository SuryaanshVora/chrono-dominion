# Chrono Dominion 🌀

Chrono Dominion is a browser-based, dark futuristic multiplayer strategy game. Players take on the role of timeline commanders fighting to control a collapsing universe. The game integrates tactical turn-based combat with time-manipulation abilities, letting players rewind, split timelines, and execute temporal strikes from previous rounds.

## Features

- **Tactical Grid Combat**: Terrain bonuses (mountains, forests, water), fog of war, critical hits, and structure captures (HQ, cities, military bases).
- **Time Manipulation Mechanic**: spend Temporal Crystals to:
  - **Rewind**: Undo previous moves/attacks of the current round.
  - **Timeline Split**: Save current board state as a branch, play ahead, and restore back if the branch turns bad.
  - **Future Vision**: Display predictions of next turn enemy movements.
  - **Temporal Strike**: Queue a timeline strike on a tile where an enemy unit was standing on a previous turn.
- **Intelligent AI Opponent**: Custom tactical AI with Easy, Medium, Hard, and Nightmare difficulties.
- **Real-Time Multiplayer**: Built-in matchmaking queue, active duels, invite links, and live synchronization powered by Flask-SocketIO.
- **Player Progression**: Gain experience points (XP), unlock custom titles (from Rift Initiate to Temporal Overlord), unlock Achievements, and view the global Leaderboard.
- **Tweet Updates**: Integrates Twitter composition so commanders can tweet about recent battle results, achievements, or turn logs.
- **Admin Analytics Dashboard**: System stats, total active users, live match tracking, and top commanders.

## Tech Stack

- **Backend**: Python, Flask, Flask-SocketIO, SQLite3, python-dotenv
- **Frontend**: Vanilla HTML5, Vanilla CSS3 (Custom Glassmorphic styles), Vanilla JS

---

## Installation & Setup Instructions

### 1. Prerequisites
- Python 3.8 or higher installed.
- Pip (Python Package Manager).

### 2. Clone/Move to Directory
Ensure all game files are placed inside a folder, for example `chrono_dominion`.

### 3. Install Dependencies
Open a command prompt or terminal in the project directory and install the packages:
```bash
pip install -r requirements.txt
```

### 4. Setup Environment Variables
Copy the `.env.example` file to `.env`:
```bash
cp .env.example .env
```
Inside `.env`, you can customize:
- `SECRET_KEY`: Used to sign session cookies.
- `PORT`: Set preferred port (default is `5000`).

### 5. Initialize & Seed Database
The application automatically checks for the database on startup and seeds it. However, to manually initialize and seed it beforehand, you can run:
```bash
python seed.py
```
This will create a `chrono_dominion.db` SQLite database populated with sample commanders, games, friend relationships, and achievements.

### 6. Run the Application
Start the Flask-SocketIO server:
```bash
python app.py
```
Alternatively, using the standard Flask command:
```bash
flask run
```

Access the game portal in your browser at `http://127.0.0.1:5000`.

---

## Playable Demo Login Credentials

For testing and verification, you can log in with these pre-seeded accounts:
1. **Username**: `Chronos_Commander` (Admin account) | **Password**: `password123`
2. **Username**: `TimeStalker` | **Password**: `password123`
3. **Username**: `Paradox_Rider` | **Password**: `password123`

---

## Testing Instructions

1. **Authentication**: Register a new user, log in, log out, or simulate a password reset flow.
2. **Lobby Creation**: Create a single-player game vs. AI or a multiplayer game from the dashboard.
3. **Combat Grid**: Click your units (infantry, mechs, etc.) to view movement highlights (blue) and attack range highlights (pink). Click targets to perform moves/attacks.
4. **Time Power**: Try using the "Timeline Split" button on your turn, move your units, then click "Restore" on the branch card to revert the state.
5. **Twitter Share**: Click the **Tweet** button next to any action log entry at the bottom of the game viewport or beside unlocked achievements to compose a Twitter update.
6. **Admin Board**: Log in as `Chronos_Commander` and click the **Admin** link in the navigation bar to inspect database and gameplay statistics.
