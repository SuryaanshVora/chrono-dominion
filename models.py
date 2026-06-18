import json
import random
from werkzeug.security import generate_password_hash, check_password_hash
from database import query_db, execute_db

# Available Titles and Achievements
TITLES = [
    {"name": "Rift Initiate", "min_xp": 0},
    {"name": "Time Conqueror", "min_xp": 500},
    {"name": "Chrono Master", "min_xp": 1500},
    {"name": "Rift Breaker", "min_xp": 3000},
    {"name": "Temporal Overlord", "min_xp": 6000}
]

ACHIEVEMENT_TYPES = {
    "FIRST_BLOOD": {"name": "First Blood", "desc": "Defeat your first enemy unit"},
    "TIME_WARPER": {"name": "Time Warper", "desc": "Use a timeline action (Rewind or Split) for the first time"},
    "CHRONO_TITAN": {"name": "Titan Summoner", "desc": "Summon a Chrono Titan to the battlefield"},
    "DOMINATOR": {"name": "Dominator", "desc": "Win a match on Hard or Nightmare difficulty"},
    "TECH_SAVVY": {"name": "Tech Savvy", "desc": "Fully research any branch to max level (Level 3)"}
}

# Unit Configurations
UNIT_TYPES = {
    "infantry": {
        "name": "Infantry",
        "hp": 100,
        "attack": 20,
        "defense": 10,
        "range": 1,
        "move": 2,
        "cost": {"energy": 20, "metal": 40, "research": 0, "crystals": 0},
        "description": "Cheap, fast production, weak attack. Special: Cover Bonus."
    },
    "mech": {
        "name": "Heavy Mech",
        "hp": 200,
        "attack": 40,
        "defense": 30,
        "range": 1,
        "move": 1,
        "cost": {"energy": 40, "metal": 90, "research": 10, "crystals": 0},
        "description": "Strong defense, moderate attack. Slow. Special: Armor Plating."
    },
    "airship": {
        "name": "Vortex Airship",
        "hp": 120,
        "attack": 30,
        "defense": 15,
        "range": 2,
        "move": 3,
        "cost": {"energy": 60, "metal": 60, "research": 20, "crystals": 0},
        "description": "High mobility, ignores water/mountains. Special: Long Range."
    },
    "chrono_titan": {
        "name": "Chrono Titan",
        "hp": 300,
        "attack": 65,
        "defense": 40,
        "range": 2,
        "move": 2,
        "cost": {"energy": 120, "metal": 120, "research": 50, "crystals": 4},
        "description": "Rare legendary unit with temporal capabilities. Special: AoE Temporal Rift."
    }
}

class UserModel:
    @staticmethod
    def create(username, password, email=None):
        pw_hash = generate_password_hash(password)
        try:
            user_id = execute_db(
                "INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)",
                (username, pw_hash, email)
            )
            # Add initial title achievement notification
            execute_db(
                "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
                (user_id, "Welcome to Chrono Dominion, Commander! Your rift journey starts now.")
            )
            return user_id
        except Exception as e:
            print(f"Error creating user: {e}")
            return None

    @staticmethod
    def authenticate(username, password):
        user = query_db("SELECT * FROM users WHERE username = ?", (username,), one=True)
        if user and check_password_hash(user['password_hash'], password):
            return user
        return None

    @staticmethod
    def get_by_id(user_id):
        return query_db("SELECT * FROM users WHERE id = ?", (user_id,), one=True)

    @staticmethod
    def add_xp(user_id, amount):
        user = UserModel.get_by_id(user_id)
        if not user:
            return
        new_xp = user['xp'] + amount
        
        # Calculate new title
        new_title = user['title']
        for title in TITLES:
            if new_xp >= title['min_xp']:
                new_title = title['name']

        execute_db(
            "UPDATE users SET xp = ?, title = ? WHERE id = ?",
            (new_xp, new_title, user_id)
        )

        if new_title != user['title']:
            execute_db(
                "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
                (user_id, f"Congratulations! You have been promoted to the rank of: {new_title}!")
            )

    @staticmethod
    def record_match_result(user_id, won):
        user = UserModel.get_by_id(user_id)
        if not user:
            return
        wins = user['wins'] + (1 if won else 0)
        losses = user['losses'] + (0 if won else 1)
        matches = user['matches_played'] + 1
        xp_gain = 100 if won else 30
        
        execute_db(
            "UPDATE users SET wins = ?, losses = ?, matches_played = ? WHERE id = ?",
            (wins, losses, matches, user_id)
        )
        UserModel.add_xp(user_id, xp_gain)

    @staticmethod
    def check_and_unlock_achievement(user_id, achievement_type):
        if achievement_type not in ACHIEVEMENT_TYPES:
            return False
        existing = query_db(
            "SELECT * FROM achievements WHERE user_id = ? AND type = ?",
            (user_id, achievement_type),
            one=True
        )
        if not existing:
            execute_db(
                "INSERT INTO achievements (user_id, type) VALUES (?, ?)",
                (user_id, achievement_type)
            )
            ach_details = ACHIEVEMENT_TYPES[achievement_type]
            execute_db(
                "INSERT INTO notifications (user_id, content) VALUES (?, ?)",
                (user_id, f"Achievement Unlocked: {ach_details['name']} - {ach_details['desc']}")
            )
            # Gain XP for achievement
            UserModel.add_xp(user_id, 150)
            return True
        return False


class GameModel:
    @staticmethod
    def create(name, creator_id, player2_id=None, player2_is_ai=True, difficulty='medium'):
        # Generate initial state
        board_state = GameModel._generate_map()
        
        # Setup resources
        # Player 1 is creator, Player 2 is AI or another user
        p2_id = "AI" if player2_is_ai else player2_id
        
        # Resource templates
        resources = {
            str(creator_id): {"energy": 100, "metal": 100, "research": 10, "crystals": 3},
            str(p2_id): {"energy": 100, "metal": 100, "research": 10, "crystals": 3}
        }
        
        # Tech tree templates (Military, Economy, Science, Time)
        research = {
            str(creator_id): {"military": 0, "economy": 0, "science": 0, "time": 0},
            str(p2_id): {"military": 0, "economy": 0, "science": 0, "time": 0}
        }
        
        board_state['resources'] = resources
        board_state['research'] = research
        
        # Add initial units
        # Player 1 spawns at (0, 0)
        # Player 2 spawns at (7, 7) (for 8x8 grid)
        board_state['units'] = [
            # Player 1 units
            {
                "id": "u_p1_1",
                "owner_id": str(creator_id),
                "type": "infantry",
                "x": 0, "y": 1,
                "hp": 100, "max_hp": 100,
                "attack": 20, "defense": 10,
                "range": 1, "move": 2,
                "has_moved": False, "has_attacked": False
            },
            {
                "id": "u_p1_2",
                "owner_id": str(creator_id),
                "type": "infantry",
                "x": 1, "y": 0,
                "hp": 100, "max_hp": 100,
                "attack": 20, "defense": 10,
                "range": 1, "move": 2,
                "has_moved": False, "has_attacked": False
            },
            # Player 2 units
            {
                "id": "u_p2_1",
                "owner_id": str(p2_id),
                "type": "infantry",
                "x": 7, "y": 6,
                "hp": 100, "max_hp": 100,
                "attack": 20, "defense": 10,
                "range": 1, "move": 2,
                "has_moved": False, "has_attacked": False
            },
            {
                "id": "u_p2_2",
                "owner_id": str(p2_id),
                "type": "infantry",
                "x": 6, "y": 7,
                "hp": 100, "max_hp": 100,
                "attack": 20, "defense": 10,
                "range": 1, "move": 2,
                "has_moved": False, "has_attacked": False
            }
        ]
        
        timeline_state = {
            "branches": [], # Saved states for Timeline Split
            "future_vision": {}, # Next turn predictions
            "temporal_strikes": [] # Strikes queued for previous positions
        }
        
        # Setup initial history
        history = [json.dumps(board_state)] # Store snapshots of board state at start of each turn
        
        board_state_json = json.dumps(board_state)
        timeline_state_json = json.dumps(timeline_state)
        history_json = json.dumps(history)
        
        status = 'active' if not player2_is_ai and player2_id else ('active' if player2_is_ai else 'waiting')
        
        game_id = execute_db(
            """INSERT INTO games 
            (name, creator_id, player1_id, player2_id, player2_is_ai, difficulty, status, active_player_id, board_state, timeline_state, history) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, creator_id, creator_id, player2_id, player2_is_ai, difficulty, status, creator_id, board_state_json, timeline_state_json, history_json)
        )
        return game_id

    @staticmethod
    def _generate_map():
        # Generates an 8x8 procedural grid map with:
        # Terrains: plain, forest, mountain, water
        # Structures: HQ (at 0,0 and 7,7), City, Military Base, Time Anomaly
        grid = []
        width = 8
        height = 8
        
        for y in range(height):
            for x in range(width):
                # Default terrain
                terrain = "plain"
                structure = None
                structure_owner = None
                resource = None
                resource_count = 0
                
                # Check for Headquarters
                if x == 0 and y == 0:
                    structure = "hq"
                    terrain = "plain"
                elif x == 7 and y == 7:
                    structure = "hq"
                    terrain = "plain"
                # Check for symmetry and distribute terrains
                elif (x == 3 and y == 4) or (x == 4 and y == 3):
                    terrain = "water"
                elif (x == 3 and y == 3) or (x == 4 and y == 4):
                    structure = "time_anomaly"
                    terrain = "plain"
                elif (x == 0 and y == 7) or (x == 7 and y == 0):
                    terrain = "mountain"
                elif (x + y) % 5 == 0:
                    terrain = "forest"
                elif (x + y) % 7 == 0:
                    terrain = "mountain"
                
                # Distribute cities and bases
                if not structure:
                    if (x == 2 and y == 2) or (x == 5 and y == 5):
                        structure = "city"
                    elif (x == 2 and y == 5) or (x == 5 and y == 2):
                        structure = "military_base"
                
                # Place resource nodes
                if not structure and terrain != "water":
                    rand = random.random()
                    if rand < 0.15:
                        resource = "metal"
                        resource_count = random.randint(50, 150)
                    elif rand < 0.30:
                        resource = "energy"
                        resource_count = random.randint(50, 150)
                    elif rand < 0.38:
                        resource = "research"
                        resource_count = random.randint(20, 50)
                
                grid.append({
                    "x": x,
                    "y": y,
                    "terrain": terrain,
                    "structure": structure,
                    "structure_owner": structure_owner,
                    "resource": resource,
                    "resource_count": resource_count
                })
                
        return {"grid": grid, "units": []}

    @staticmethod
    def get_game(game_id):
        return query_db("SELECT * FROM games WHERE id = ?", (game_id,), one=True)

    @staticmethod
    def get_user_games(user_id):
        # Return all active and completed games for this user
        return query_db(
            """SELECT g.*, u1.username as p1_username, 
            COALESCE(u2.username, 'AI') as p2_username 
            FROM games g
            JOIN users u1 ON g.player1_id = u1.id
            LEFT JOIN users u2 ON g.player2_id = u2.id
            WHERE g.player1_id = ? OR g.player2_id = ? 
            ORDER BY g.updated_at DESC""",
            (user_id, user_id)
        )

    @staticmethod
    def get_leaderboard():
        return query_db("SELECT username, xp, title, wins, losses, matches_played FROM users ORDER BY xp DESC LIMIT 20")

    @staticmethod
    def get_admin_stats():
        users_count = query_db("SELECT count(*) as count FROM users", one=True)['count']
        matches_count = query_db("SELECT count(*) as count FROM games", one=True)['count']
        active_matches = query_db("SELECT count(*) as count FROM games WHERE status = 'active'", one=True)['count']
        
        # Compute dynamic stats
        top_players = query_db("SELECT username, wins, xp FROM users ORDER BY wins DESC LIMIT 5")
        
        return {
            "users_count": users_count,
            "matches_count": matches_count,
            "active_matches": active_matches,
            "top_players": [dict(p) for p in top_players]
        }

    @staticmethod
    def join_game(game_id, player2_id):
        game = GameModel.get_game(game_id)
        if not game or game['status'] != 'waiting':
            return False
            
        board = json.loads(game['board_state'])
        
        # Update P2 key in resources and research
        p1_id = str(game['player1_id'])
        p2_id = str(player2_id)
        
        # Swap "None" or temporary key to actual player2_id
        temp_key = None
        for key in list(board['resources'].keys()):
            if key != p1_id:
                temp_key = key
                break
        
        if temp_key:
            board['resources'][p2_id] = board['resources'].pop(temp_key)
            board['research'][p2_id] = board['research'].pop(temp_key)
            
            # Update unit owners
            for u in board['units']:
                if u['owner_id'] == temp_key:
                    u['owner_id'] = p2_id
                    u['id'] = u['id'].replace("p2", f"p_{p2_id}")

        board_state_json = json.dumps(board)
        
        execute_db(
            "UPDATE games SET player2_id = ?, status = 'active', board_state = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (player2_id, board_state_json, game_id)
        )
        return True

    @staticmethod
    def execute_turn_actions(game_id, player_id, actions):
        # Actions: list of actions (move, attack, summon, research, timeline)
        # We fetch current state, apply them, perform validation, and compute results
        game = GameModel.get_game(game_id)
        if not game or game['status'] != 'active':
            return {"error": "Game is not active"}
            
        if str(game['active_player_id']) != str(player_id):
            return {"error": "Not your turn"}
            
        board = json.loads(game['board_state'])
        timeline = json.loads(game['timeline_state'])
        history = json.loads(game['history'])
        
        # Record pre-turn state to history (for rewind purposes)
        # Limit history length to 5 turns to prevent sqlite column limits
        if len(history) > 10:
            history.pop(0)
            
        # Process actions
        # Detailed action formats:
        # Move: {"type": "move", "unit_id": "...", "x": X, "y": Y}
        # Attack: {"type": "attack", "attacker_id": "...", "target_id": "..."}
        # Summon: {"type": "summon", "unit_type": "...", "x": X, "y": Y}
        # Research: {"type": "research", "branch": "..."}
        # Timeline: {"type": "timeline", "action": "rewind" / "split" / "merge" / "future" / "strike", ...}
        
        p_str = str(player_id)
        p_res = board['resources'][p_str]
        p_tech = board['research'][p_str]
        
        results = []
        
        # Reset movement flags for units owned by player at start of processing
        for u in board['units']:
            if str(u['owner_id']) == p_str:
                u['has_moved'] = False
                u['has_attacked'] = False
                
        # Run timeline strike triggers (if any were queued for this turn)
        # Temporal strike strikes a coordinate with damages
        active_strikes = []
        for strike in timeline.get('temporal_strikes', []):
            if strike['turn'] == game['current_turn']:
                active_strikes.append(strike)
                
        for strike in active_strikes:
            tx, ty = strike['x'], strike['y']
            # Find any unit currently on tx, ty
            for target_unit in board['units']:
                if target_unit['x'] == tx and target_unit['y'] == ty:
                    damage = 40
                    # Apply defense reduction
                    def_rating = target_unit['defense']
                    net_damage = max(10, damage - def_rating)
                    target_unit['hp'] -= net_damage
                    results.append(f"Temporal Strike hit unit {target_unit['type']} at ({tx},{ty}) dealing {net_damage} damage.")
            # Remove from queue
            timeline['temporal_strikes'].remove(strike)

        for act in actions:
            act_type = act.get('type')
            
            if act_type == 'move':
                uid = act.get('unit_id')
                tx, ty = int(act.get('x')), int(act.get('y'))
                unit = next((u for u in board['units'] if u['id'] == uid), None)
                
                if not unit or str(unit['owner_id']) != p_str:
                    results.append(f"Move failed: unit {uid} not found or not owned.")
                    continue
                if unit['has_moved']:
                    results.append(f"Move failed: unit {uid} already moved.")
                    continue
                    
                # Validate range and pathing (simplified: Manhattan distance)
                dist = abs(unit['x'] - tx) + abs(unit['y'] - ty)
                if dist > unit['move']:
                    results.append(f"Move failed: destination out of range.")
                    continue
                    
                # Check terrain impassability
                tile = next((t for t in board['grid'] if t['x'] == tx and t['y'] == ty), None)
                if not tile or tile['terrain'] == 'water' and unit['type'] != 'airship':
                    results.append(f"Move failed: impassable terrain.")
                    continue
                    
                # Check occupied tile
                occupied = any(u['x'] == tx and u['y'] == ty for u in board['units'])
                if occupied:
                    results.append(f"Move failed: tile occupied.")
                    continue
                    
                # Execute move
                unit['x'] = tx
                unit['y'] = ty
                unit['has_moved'] = True
                results.append(f"Unit {unit['type']} moved to ({tx}, {ty}).")
                
                # Check resource capture
                if tile['resource'] and tile['resource_count'] > 0:
                    amount = min(tile['resource_count'], 20)
                    tile['resource_count'] -= amount
                    p_res[tile['resource']] += amount
                    results.append(f"Gathered {amount} {tile['resource']} from node.")
                    
                # Check structure capture
                if tile['structure'] in ['city', 'military_base'] and tile['structure_owner'] != p_str:
                    tile['structure_owner'] = p_str
                    results.append(f"Captured {tile['structure']} at ({tx}, {ty})!")
                    
            elif act_type == 'attack':
                uid = act.get('unit_id')
                target_uid = act.get('target_id')
                unit = next((u for u in board['units'] if u['id'] == uid), None)
                target = next((u for u in board['units'] if u['id'] == target_uid), None)
                
                if not unit or not target or str(unit['owner_id']) != p_str:
                    results.append("Attack failed: unit not found or not owned.")
                    continue
                if unit['has_attacked']:
                    results.append("Attack failed: unit already attacked.")
                    continue
                    
                # Distance validation
                dist = abs(unit['x'] - target['x']) + abs(unit['y'] - target['y'])
                if dist > unit['range']:
                    results.append("Attack failed: target out of range.")
                    continue
                    
                # Battle combat formulas
                atk = unit['attack']
                # Research modifier (Military)
                atk *= (1 + p_tech['military'] * 0.1)
                
                # Terrain defender bonus
                target_tile = next((t for t in board['grid'] if t['x'] == target['x'] and t['y'] == target['y']), None)
                def_bonus = 0
                if target_tile:
                    if target_tile['terrain'] == 'mountain':
                        def_bonus = 15
                    elif target_tile['terrain'] == 'forest':
                        def_bonus = 8
                    if target_tile['structure'] == 'military_base':
                        def_bonus = 20
                        
                final_def = target['defense'] + def_bonus
                
                # Critical hit (10% chance)
                is_crit = random.random() < 0.1
                dmg = max(10, int(atk - final_def))
                if is_crit:
                    dmg = int(dmg * 1.5)
                    results.append("CRITICAL HIT!")
                    
                target['hp'] -= dmg
                unit['has_attacked'] = True
                results.append(f"Unit {unit['type']} attacked enemy {target['type']} dealing {dmg} damage.")
                
                # If target dies
                if target['hp'] <= 0:
                    board['units'].remove(target)
                    results.append(f"Enemy {target['type']} was destroyed!")
                    UserModel.check_and_unlock_achievement(player_id, "FIRST_BLOOD")
                    
            elif act_type == 'summon':
                utype = act.get('unit_type')
                tx, ty = int(act.get('x')), int(act.get('y'))
                
                if utype not in UNIT_TYPES:
                    results.append("Summon failed: invalid unit type.")
                    continue
                    
                cfg = UNIT_TYPES[utype]
                cost = cfg['cost']
                
                # Verify resources
                if (p_res['energy'] < cost['energy'] or 
                    p_res['metal'] < cost['metal'] or 
                    p_res['research'] < cost['research'] or 
                    p_res['crystals'] < cost['crystals']):
                    results.append(f"Summon failed: insufficient resources for {cfg['name']}.")
                    continue
                    
                # Verify location: Must be adjacent to a city or HQ owned by the player
                tile = next((t for t in board['grid'] if t['x'] == tx and t['y'] == ty), None)
                if not tile or tile['terrain'] == 'water' and utype != 'airship':
                    results.append("Summon failed: invalid terrain.")
                    continue
                    
                occupied = any(u['x'] == tx and u['y'] == ty for u in board['units'])
                if occupied:
                    results.append("Summon failed: tile occupied.")
                    continue
                    
                # Check base adjacency
                owned_structures = [t for t in board['grid'] if t['structure'] in ['hq', 'city', 'military_base'] and str(t['structure_owner']) == p_str or (t['structure'] == 'hq' and p_str == str(game['player1_id']) and t['x'] == 0 and t['y'] == 0) or (t['structure'] == 'hq' and p_str != str(game['player1_id']) and t['x'] == 7 and t['y'] == 7)]
                adjacent = False
                for struct in owned_structures:
                    if abs(struct['x'] - tx) + abs(struct['y'] - ty) <= 1:
                        adjacent = True
                        break
                
                if not adjacent and not (tx == 0 and ty == 0 and p_str == str(game['player1_id'])) and not (tx == 7 and ty == 7 and p_str != str(game['player1_id'])):
                    results.append("Summon failed: must summon adjacent to owned structure.")
                    continue
                    
                # Spend resources
                p_res['energy'] -= cost['energy']
                p_res['metal'] -= cost['metal']
                p_res['research'] -= cost['research']
                p_res['crystals'] -= cost['crystals']
                
                # Spawn unit
                uid = f"u_{p_str}_{random.randint(1000, 9999)}"
                new_unit = {
                    "id": uid,
                    "owner_id": p_str,
                    "type": utype,
                    "x": tx, "y": ty,
                    "hp": cfg['hp'], "max_hp": cfg['hp'],
                    "attack": cfg['attack'], "defense": cfg['defense'],
                    "range": cfg['range'], "move": cfg['move'],
                    "has_moved": True, "has_attacked": True # Can't move/attack on summon turn
                }
                board['units'].append(new_unit)
                results.append(f"Summoned {cfg['name']} at ({tx}, {ty})!")
                
                if utype == 'chrono_titan':
                    UserModel.check_and_unlock_achievement(player_id, "CHRONO_TITAN")
                    
            elif act_type == 'research':
                branch = act.get('branch') # military, economy, science, time
                if branch not in p_tech:
                    results.append("Research failed: invalid branch.")
                    continue
                    
                curr_lvl = p_tech[branch]
                if curr_lvl >= 3:
                    results.append("Research failed: already max level.")
                    continue
                    
                cost_metal = (curr_lvl + 1) * 40
                cost_research = (curr_lvl + 1) * 15
                
                if p_res['metal'] < cost_metal or p_res['research'] < cost_research:
                    results.append(f"Research failed: insufficient resources (needs {cost_metal} metal, {cost_research} research).")
                    continue
                    
                # Deduct resources
                p_res['metal'] -= cost_metal
                p_res['research'] -= cost_research
                
                # Upgrade tech
                p_tech[branch] += 1
                results.append(f"Upgraded {branch.capitalize()} tech to Level {p_tech[branch]}!")
                
                if p_tech[branch] == 3:
                    UserModel.check_and_unlock_achievement(player_id, "TECH_SAVVY")
                    
            elif act_type == 'timeline':
                sub_act = act.get('action')
                
                # Verify crystal cost (base cost 1, max level of Time Research decreases cost of certain split actions)
                # Rewind: 1 crystal
                # Split: 2 crystals
                # Future Vision: 1 crystal
                # Temporal Strike: 2 crystals
                crystal_costs = {"rewind": 1, "split": 2, "future_vision": 1, "temporal_strike": 2}
                cost = crystal_costs.get(sub_act, 1)
                
                if p_res['crystals'] < cost:
                    results.append(f"Timeline action {sub_act} failed: needs {cost} Temporal Crystals.")
                    continue
                    
                if sub_act == 'rewind':
                    # Revert board state to last turn
                    if len(history) > 1:
                        # Pop the current state
                        history.pop() # current state snapshot
                        prev_state = json.loads(history[-1])
                        # Keep resources/research of current turn so rewind doesn't refund resources spent on timeline
                        prev_state['resources'] = board['resources']
                        prev_state['research'] = board['research']
                        board = prev_state
                        
                        # Deduct crystals
                        board['resources'][p_str]['crystals'] -= cost
                        results.append("TIMELINE REWOUND! Reverted battlefield to previous turn.")
                        UserModel.check_and_unlock_achievement(player_id, "TIME_WARPER")
                    else:
                        results.append("Rewind failed: no history available.")
                        
                elif sub_act == 'split':
                    # Save current state as branch
                    branch_data = {
                        "name": f"Branch #{len(timeline['branches']) + 1}",
                        "board_state": json.dumps(board),
                        "turn": game['current_turn']
                    }
                    timeline['branches'].append(branch_data)
                    p_res['crystals'] -= cost
                    results.append("TIMELINE SPLIT! Created alternate strategic branch.")
                    UserModel.check_and_unlock_achievement(player_id, "TIME_WARPER")
                    
                elif sub_act == 'restore_branch':
                    # Restore saved state from index
                    idx = int(act.get('branch_index'))
                    if 0 <= idx < len(timeline['branches']):
                        branch_board = json.loads(timeline['branches'][idx]['board_state'])
                        # Keep current resources/research
                        branch_board['resources'] = board['resources']
                        branch_board['research'] = board['research']
                        board = branch_board
                        results.append(f"Restored battlefield to {timeline['branches'][idx]['name']}.")
                    else:
                        results.append("Branch restore failed: invalid branch index.")
                        
                elif sub_act == 'future_vision':
                    # Reveal predicted opponent moves
                    p_res['crystals'] -= cost
                    # Generate predictions
                    opp_id = "AI" if game['player2_is_ai'] else str(game['player2_id'] if p_str == str(game['player1_id']) else game['player1_id'])
                    predictions = GameModel._predict_opponent_moves(board, opp_id, game['difficulty'])
                    timeline['future_vision'][opp_id] = predictions
                    results.append("FUTURE VISION ACTIVE! Revealed predicted enemy outcomes.")
                    
                elif sub_act == 'temporal_strike':
                    # Attack coordinate from a previous turn
                    tx, ty = int(act.get('x')), int(act.get('y'))
                    target_turn = game['current_turn'] + 1 # Strike is queued to trigger at start of next turn
                    timeline['temporal_strikes'].append({
                        "turn": target_turn,
                        "x": tx,
                        "y": ty,
                        "player_id": player_id
                    })
                    p_res['crystals'] -= cost
                    results.append(f"Queued Temporal Strike on coordinate ({tx}, {ty}) for turn {target_turn}.")

        # Regenerate resources from captured cities/HQ
        # HQ: +20 energy, +20 metal, +5 research
        # City: +10 energy, +10 metal, +2 research
        # Military Base: +5 energy, +5 metal, +1 research
        # Apply economy tech bonus: level 1 (+10%), level 2 (+20%), level 3 (+30%)
        econ_lvl = p_tech['economy']
        mult = 1.0 + (econ_lvl * 0.1)
        
        income = {"energy": 0, "metal": 0, "research": 0, "crystals": 0}
        for tile in board['grid']:
            owner = str(tile['structure_owner'])
            # Match HQ owner based on coordinates
            if tile['structure'] == 'hq':
                hq_owner = str(game['player1_id']) if (tile['x'] == 0 and tile['y'] == 0) else (str(game['player2_id']) if not game['player2_is_ai'] else "AI")
                if hq_owner == p_str:
                    income['energy'] += 25
                    income['metal'] += 25
                    income['research'] += 6
            elif tile['structure'] == 'city' and owner == p_str:
                income['energy'] += 15
                income['metal'] += 15
                income['research'] += 3
            elif tile['structure'] == 'military_base' and owner == p_str:
                income['energy'] += 8
                income['metal'] += 8
                income['research'] += 2
            elif tile['structure'] == 'time_anomaly':
                # If a unit stands on it
                standing_unit = next((u for u in board['units'] if u['x'] == tile['x'] and u['y'] == tile['y']), None)
                if standing_unit and str(standing_unit['owner_id']) == p_str:
                    income['crystals'] += 1
                    
        p_res['energy'] += int(income['energy'] * mult)
        p_res['metal'] += int(income['metal'] * mult)
        p_res['research'] += int(income['research'] * mult)
        p_res['crystals'] += income['crystals']
        
        # Turn progression
        # If it's a single-player game, we run the AI immediately and return the combined results
        # If multiplayer, we toggle active_player_id
        next_turn = game['current_turn']
        status = game['status']
        winner_id = game['winner_id']
        
        # Check Win Conditions
        # Win if opponent HQ is captured or all opponent units + HQ owners are gone
        p1_hq_captured = False
        p2_hq_captured = False
        
        for tile in board['grid']:
            if tile['structure'] == 'hq':
                if tile['x'] == 0 and tile['y'] == 0:
                    # HQ 1
                    if tile['structure_owner'] and str(tile['structure_owner']) != str(game['player1_id']):
                        p1_hq_captured = True
                elif tile['x'] == 7 and tile['y'] == 7:
                    # HQ 2
                    opp_owner = str(game['player2_id']) if not game['player2_is_ai'] else "AI"
                    if tile['structure_owner'] and str(tile['structure_owner']) != opp_owner:
                        p2_hq_captured = True

        # Check if all units are dead
        p1_units_alive = any(str(u['owner_id']) == str(game['player1_id']) for u in board['units'])
        p2_id_str = "AI" if game['player2_is_ai'] else str(game['player2_id'])
        p2_units_alive = any(str(u['owner_id']) == p2_id_str for u in board['units'])

        if p1_hq_captured or (not p1_units_alive and game['current_turn'] > 2):
            status = 'finished'
            winner_id = game['player2_id'] if not game['player2_is_ai'] else -1 # -1 is AI
            results.append("PLAYER 2 / AI WINS THE GAME!")
        elif p2_hq_captured or (not p2_units_alive and game['current_turn'] > 2):
            status = 'finished'
            winner_id = game['player1_id']
            results.append("PLAYER 1 WINS THE GAME!")
            # Award achievements and XP
            UserModel.record_match_result(game['player1_id'], True)
            if game['player2_is_ai'] and game['difficulty'] in ['hard', 'nightmare']:
                UserModel.check_and_unlock_achievement(game['player1_id'], "DOMINATOR")
        
        if status != 'finished':
            if game['player2_is_ai']:
                # Run AI turn
                ai_results = GameModel._run_ai_turn(board, game['difficulty'], str(game['player1_id']))
                results.extend(ai_results)
                
                # Check Win Conditions again after AI actions
                p1_hq_captured_after = False
                p2_hq_captured_after = False
                for tile in board['grid']:
                    if tile['structure'] == 'hq':
                        if tile['x'] == 0 and tile['y'] == 0:
                            if tile['structure_owner'] and str(tile['structure_owner']) != str(game['player1_id']):
                                p1_hq_captured_after = True
                        elif tile['x'] == 7 and tile['y'] == 7:
                            if tile['structure_owner'] and str(tile['structure_owner']) != "AI":
                                p2_hq_captured_after = True
                                
                p1_units_alive_after = any(str(u['owner_id']) == str(game['player1_id']) for u in board['units'])
                p2_units_alive_after = any(str(u['owner_id']) == "AI" for u in board['units'])
                
                if p1_hq_captured_after or not p1_units_alive_after:
                    status = 'finished'
                    winner_id = -1 # AI
                    results.append("AI HAS DEFEATED YOU!")
                    UserModel.record_match_result(game['player1_id'], False)
                elif p2_hq_captured_after or not p2_units_alive_after:
                    status = 'finished'
                    winner_id = game['player1_id']
                    results.append("CONGRATULATIONS! YOU HAVE DEFEATED THE AI!")
                    UserModel.record_match_result(game['player1_id'], True)
                    if game['difficulty'] in ['hard', 'nightmare']:
                        UserModel.check_and_unlock_achievement(game['player1_id'], "DOMINATOR")
                
                next_turn += 1
                active_player_id = game['player1_id']
            else:
                # Multiplayer toggle active player
                active_player_id = game['player2_id'] if str(game['active_player_id']) == str(game['player1_id']) else game['player1_id']
                if active_player_id == game['player1_id']:
                    next_turn += 1
        else:
            # Game is finished
            active_player_id = None
            
        # Append updated board snapshot to history
        history.append(json.dumps(board))
        
        # Save updated data
        board_state_json = json.dumps(board)
        timeline_json = json.dumps(timeline)
        history_json = json.dumps(history)
        
        execute_db(
            """UPDATE games SET 
            board_state = ?, timeline_state = ?, history = ?, 
            current_turn = ?, active_player_id = ?, status = ?, winner_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?""",
            (board_state_json, timeline_json, history_json, next_turn, active_player_id, status, winner_id, game_id)
        )
        
        # Log event
        execute_db(
            "INSERT INTO timeline_events (game_id, turn, action_type, player_id, details) VALUES (?, ?, ?, ?, ?)",
            (game_id, game['current_turn'], 'turn_complete', player_id, json.dumps({"results": results}))
        )
        
        return {"results": results, "board_state": board, "timeline_state": timeline, "status": status, "winner_id": winner_id, "current_turn": next_turn}

    @staticmethod
    def _predict_opponent_moves(board, opp_id, difficulty):
        # Predict moves based on difficulty
        predictions = []
        opp_units = [u for u in board['units'] if str(u['owner_id']) == str(opp_id)]
        
        for u in opp_units:
            # Suggest a coordinate they are likely to move to
            if difficulty == 'easy':
                tx = max(0, min(7, u['x'] + random.choice([-1, 0, 1])))
                ty = max(0, min(7, u['y'] + random.choice([-1, 0, 1])))
                predictions.append({"unit_id": u['id'], "action": "move", "x": tx, "y": ty})
            else:
                # Move towards the center/enemy base
                target_x, target_y = (0, 0) # Head towards player 1 HQ
                dx = -1 if u['x'] > target_x else (1 if u['x'] < target_x else 0)
                dy = -1 if u['y'] > target_y else (1 if u['y'] < target_y else 0)
                tx = max(0, min(7, u['x'] + dx))
                ty = max(0, min(7, u['y'] + dy))
                predictions.append({"unit_id": u['id'], "action": "move/attack", "x": tx, "y": ty})
                
        return predictions

    @staticmethod
    def _run_ai_turn(board, difficulty, player_id):
        # AI turn execution
        ai_units = [u for u in board['units'] if str(u['owner_id']) == "AI"]
        player_units = [u for u in board['units'] if str(u['owner_id']) == player_id]
        
        results = []
        
        # AI Income/Resources
        ai_res = board['resources']["AI"]
        ai_tech = board['research']["AI"]
        
        # Step 1: AI Purchases/Summons (if resources allow)
        # Easy/Medium summon Infantry. Hard/Nightmare summon Mechs and Airships
        if ai_res['metal'] >= 40 and ai_res['energy'] >= 20:
            summon_type = 'infantry'
            if difficulty in ['hard', 'nightmare'] and ai_res['metal'] >= 90 and ai_res['energy'] >= 40:
                summon_type = random.choice(['mech', 'airship', 'infantry'])
                
            cfg = UNIT_TYPES[summon_type]
            
            # Find a valid tile adjacent to AI HQ (7, 7)
            summon_tiles = [(6, 7), (7, 6), (6, 6)]
            valid_tile = None
            for tx, ty in summon_tiles:
                occupied = any(u['x'] == tx and u['y'] == ty for u in board['units'])
                if not occupied:
                    valid_tile = (tx, ty)
                    break
                    
            if valid_tile:
                tx, ty = valid_tile
                # Deduct resources
                ai_res['energy'] -= cfg['cost']['energy']
                ai_res['metal'] -= cfg['cost']['metal']
                ai_res['research'] -= cfg['cost']['research']
                
                uid = f"u_ai_{random.randint(1000, 9999)}"
                new_unit = {
                    "id": uid,
                    "owner_id": "AI",
                    "type": summon_type,
                    "x": tx, "y": ty,
                    "hp": cfg['hp'], "max_hp": cfg['hp'],
                    "attack": cfg['attack'], "defense": cfg['defense'],
                    "range": cfg['range'], "move": cfg['move'],
                    "has_moved": True, "has_attacked": True
                }
                board['units'].append(new_unit)
                results.append(f"AI summoned {cfg['name']} at ({tx}, {ty}).")

        # Step 2: AI Tech Research
        if ai_res['metal'] >= 80 and ai_res['research'] >= 30:
            branch = random.choice(['military', 'economy', 'science'])
            if ai_tech[branch] < 3:
                ai_tech[branch] += 1
                ai_res['metal'] -= 40
                ai_res['research'] -= 15
                results.append(f"AI researched {branch.capitalize()} to Level {ai_tech[branch]}!")

        # Step 3: Move and Attack for AI Units
        for u in ai_units:
            # Find closest enemy unit
            closest_enemy = None
            min_dist = 999
            for pe in player_units:
                dist = abs(u['x'] - pe['x']) + abs(u['y'] - pe['y'])
                if dist < min_dist:
                    min_dist = dist
                    closest_enemy = pe
                    
            # If no player units, target player HQ at (0, 0)
            target_x, target_y = (0, 0)
            if closest_enemy:
                target_x, target_y = closest_enemy['x'], closest_enemy['y']
                
            # Determine movement
            if min_dist > u['range']:
                # Move towards target
                dx = -1 if u['x'] > target_x else (1 if u['x'] < target_x else 0)
                dy = -1 if u['y'] > target_y else (1 if u['y'] < target_y else 0)
                
                # Check step bounds
                step_x = max(0, min(7, u['x'] + dx * u['move']))
                step_y = max(0, min(7, u['y'] + dy * u['move']))
                
                # Verify tile occupancy and terrain
                tile = next((t for t in board['grid'] if t['x'] == step_x and t['y'] == step_y), None)
                occupied = any(un['x'] == step_x and un['y'] == step_y for un in board['units'])
                
                if tile and not occupied and (tile['terrain'] != 'water' or u['type'] == 'airship'):
                    u['x'] = step_x
                    u['y'] = step_y
                    
                    # Capture structures
                    if tile['structure'] in ['city', 'military_base'] and tile['structure_owner'] != 'AI':
                        tile['structure_owner'] = 'AI'
                        results.append(f"AI captured {tile['structure']} at ({step_x}, {step_y})!")
            
            # Recalculate distance after move for potential attack
            if closest_enemy:
                dist = abs(u['x'] - closest_enemy['x']) + abs(u['y'] - closest_enemy['y'])
                if dist <= u['range']:
                    # Attack!
                    atk = u['attack'] * (1 + ai_tech['military'] * 0.1)
                    
                    # Defense adjustments
                    target_tile = next((t for t in board['grid'] if t['x'] == closest_enemy['x'] and t['y'] == closest_enemy['y']), None)
                    def_bonus = 0
                    if target_tile:
                        if target_tile['terrain'] == 'mountain':
                            def_bonus = 15
                        elif target_tile['terrain'] == 'forest':
                            def_bonus = 8
                        if target_tile['structure'] == 'military_base':
                            def_bonus = 20
                            
                    final_def = closest_enemy['defense'] + def_bonus
                    dmg = max(10, int(atk - final_def))
                    
                    closest_enemy['hp'] -= dmg
                    results.append(f"AI {u['type']} attacked your {closest_enemy['type']} at ({closest_enemy['x']},{closest_enemy['y']}) for {dmg} damage!")
                    
                    if closest_enemy['hp'] <= 0:
                        board['units'].remove(closest_enemy)
                        player_units.remove(closest_enemy)
                        results.append(f"Your {closest_enemy['type']} was destroyed!")

        return results
