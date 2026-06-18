import os
import json
from database import init_db, query_db, execute_db
from models import UserModel, GameModel

def seed_data():
    print("Initializing Database...")
    init_db()
    
    # Check if we already have users
    count_row = query_db("SELECT count(*) as count FROM users", one=True)
    if count_row and count_row['count'] > 0:
        print("Database already seeded. Skipping.")
        return
        
    print("Seeding sample users...")
    # Password for all sample users will be "password123"
    u1 = UserModel.create("Chronos_Commander", "password123", "chronos@chrono.domain")
    u2 = UserModel.create("TimeStalker", "password123", "stalker@chrono.domain")
    u3 = UserModel.create("Paradox_Rider", "password123", "paradox@chrono.domain")
    u4 = UserModel.create("Rift_Weaver", "password123", "weaver@chrono.domain")
    
    # Update some stats and XP
    UserModel.add_xp(u1, 1200) # Should be Chrono Master
    UserModel.record_match_result(u1, True)
    UserModel.record_match_result(u1, True)
    UserModel.record_match_result(u1, False)
    
    UserModel.add_xp(u2, 600)  # Should be Time Conqueror
    UserModel.record_match_result(u2, True)
    UserModel.record_match_result(u2, False)
    
    UserModel.add_xp(u3, 200)  # Rift Initiate
    
    # Seed Friends
    print("Seeding friends...")
    execute_db("INSERT INTO friends (user_id, friend_id, status) VALUES (?, ?, ?)", (u1, u2, 'accepted'))
    execute_db("INSERT INTO friends (user_id, friend_id, status) VALUES (?, ?, ?)", (u1, u3, 'pending'))
    execute_db("INSERT INTO friends (user_id, friend_id, status) VALUES (?, ?, ?)", (u2, u4, 'accepted'))
    
    # Seed Achievements
    print("Seeding achievements...")
    UserModel.check_and_unlock_achievement(u1, "FIRST_BLOOD")
    UserModel.check_and_unlock_achievement(u1, "TIME_WARPER")
    UserModel.check_and_unlock_achievement(u2, "FIRST_BLOOD")
    
    # Seed Games
    print("Seeding games...")
    # Single player game with AI (active)
    GameModel.create("Timeline Echoes", u1, player2_is_ai=True, difficulty="medium")
    # Multi player game (waiting)
    GameModel.create("Grand Paradox Rift", u1, player2_is_ai=False)
    # Finished game
    g3 = GameModel.create("Vortex Skirmish", u2, player2_id=u3, player2_is_ai=False)
    execute_db("UPDATE games SET status = 'finished', winner_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (u2, g3))
    
    print("Database seeding completed successfully!")

if __name__ == "__main__":
    from app import app
    with app.app_context():
        seed_data()
