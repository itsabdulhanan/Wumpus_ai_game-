from flask import Flask, jsonify, request, send_from_directory
from wumpus_world import Environment, Agent
import os

app = Flask(__name__, static_folder='.', static_url_path='')

# Global game state (for simplicity in this single-player local demo)
game_env = None
game_agent = None

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/api/start', methods=['POST'])
def start_game():
    global game_env, game_agent
    game_env = Environment()
    game_agent = Agent()
    return jsonify(get_game_state())

@app.route('/api/state', methods=['GET'])
def get_state():
    if game_env is None:
        return jsonify({'error': 'Game not started'}), 400
    return jsonify(get_game_state())

@app.route('/api/action', methods=['POST'])
def action():
    global game_env, game_agent
    if game_env is None:
        return jsonify({'error': 'Game not started'}), 400
    
    data = request.json
    action = data.get('action')
    
    if action not in ['Move', 'TurnLeft', 'TurnRight', 'Grab', 'Climb', 'Shoot']:
        return jsonify({'error': 'Invalid action'}), 400
        
    result = game_env.execute_action(action)
    
    # Update agent knowledge if we are keeping them in sync, 
    # but for manual play we might not need to update the AI agent's internal state 
    # unless we want to switch between manual and AI. 
    # Let's try to keep them somewhat consistent if possible, or just ignore AI state for manual moves.
    # Ideally, if user moves manually, AI state gets desynchronized. 
    # So if we want "AI Assist", we should probably just re-instantiate Agent or let it be.
    
    return jsonify(get_game_state(result))

@app.route('/api/ai-step', methods=['POST'])
def ai_step():
    global game_env, game_agent
    if game_env is None:
        return jsonify({'error': 'Game not started'}), 400
        
    percept = game_env.get_percept()
    action = game_agent.act(percept)
    
    # Handle climb at 0,0 specifically if game logic doesn't auto-handle it
    if action == 'Climb' and game_env.agent_pos == (0,0):
        # The agent decided to climb out
        pass
        
    result = game_env.execute_action(action)
    return jsonify(get_game_state(result, last_action=action))

def get_game_state(action_result=None, last_action=None):
    """
    Returns a dictionary representation of the game state.
    """
    state = {
        'grid_size': game_env.grid_size,
        'agent_pos': game_env.agent_pos,
        'agent_dir': game_env.agent_dir,
        'score': game_env.score,
        'game_over': game_env.game_over,
        'gold_pos': game_env.gold_pos, # Cheating/God mode for UI
        'wumpus_pos': game_env.wumpus_pos,
        'pits': list(game_env.pits),
        'percepts': game_env.get_percept(),
        'action_result': action_result,
        'last_action': last_action,
        'wumpus_alive': game_env.wumpus_alive,
        'has_gold': game_env.has_gold
    }
    return state

if __name__ == '__main__':
    app.run(debug=True, port=5000)
