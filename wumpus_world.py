import random
import sys
import threading
import webbrowser

# Constants
SIZE = 4
PIT_PROB = 0.2

class Environment:
    def __init__(self):
        self.grid_size = SIZE
        self.grid = [['' for _ in range(SIZE)] for _ in range(SIZE)]
        self.agent_pos = (0, 0)
        self.agent_dir = 0  # 0: East, 1: North, 2: West, 3: South
        self.wumpus_pos = None
        self.gold_pos = None
        self.pits = set()
        self.wumpus_alive = True
        self.has_gold = False
        self.game_over = False
        self.score = 0
        
        self.generate_world()

    def generate_world(self):
        cells = [(x, y) for x in range(SIZE) for y in range(SIZE)]
        cells.remove((0, 0))  # Start position must be safe
        
        # Place Wumpus
        self.wumpus_pos = random.choice(cells)
        
        # Place Gold
        self.gold_pos = random.choice(cells) # Gold can be with Wumpus
        
        # Place Pits
        for cell in cells:
            if cell != self.gold_pos and random.random() < PIT_PROB:
                self.pits.add(cell)
                
    def get_percept(self):
        x, y = self.agent_pos
        stench = False
        breeze = False
        glitter = False
        bump = False # Handled in move
        scream = False # Handled in shoot
        
        # Check for Stench (Wumpus in adjacent)
        for nx, ny in self.get_neighbors(x, y):
            if (nx, ny) == self.wumpus_pos:
                stench = True
        
        # Check for Breeze (Pit in adjacent)
        for nx, ny in self.get_neighbors(x, y):
            if (nx, ny) in self.pits:
                breeze = True
                
        # Check for Glitter (Gold in current)
        if (x, y) == self.gold_pos:
            glitter = True
            
        return {'Stench': stench, 'Breeze': breeze, 'Glitter': glitter, 'Bump': bump, 'Scream': scream}

    def execute_action(self, action):
        self.score -= 1
        if action == 'TurnLeft':
            self.agent_dir = (self.agent_dir + 1) % 4
        elif action == 'TurnRight':
            self.agent_dir = (self.agent_dir - 1) % 4
        elif action == 'Move':
            dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1)][self.agent_dir]
            nx, ny = self.agent_pos[0] + dx, self.agent_pos[1] + dy
            if 0 <= nx < SIZE and 0 <= ny < SIZE:
                self.agent_pos = (nx, ny)
                # Check for death
                if (nx, ny) == self.wumpus_pos and self.wumpus_alive:
                    self.score -= 1000
                    self.game_over = True
                    print("Died by Wumpus!")
                elif (nx, ny) in self.pits:
                    self.score -= 1000
                    self.game_over = True
                    print("Died by Pit!")
            else:
                return {'Bump': True} # Bump logic needs to be handled in percept or return
        elif action == 'Grab':
            if self.agent_pos == self.gold_pos:
                self.has_gold = True
                self.gold_pos = None # Remove gold from grid
        elif action == 'Climb':
            if self.agent_pos == (0, 0):
                self.game_over = True
                if self.has_gold:
                    self.score += 1000
        elif action == 'Shoot':
            self.score -= 9 # -1 already deducted, so -10 total
            if self.wumpus_alive:
                wx, wy = self.wumpus_pos
                ax, ay = self.agent_pos
                hit = False
                if self.agent_dir == 0: # East
                    if wy == ay and wx > ax: hit = True
                elif self.agent_dir == 1: # North
                    if wx == ax and wy > ay: hit = True
                elif self.agent_dir == 2: # West
                    if wy == ay and wx < ax: hit = True
                elif self.agent_dir == 3: # South
                    if wx == ax and wy < ay: hit = True
                
                if hit:
                    self.wumpus_alive = False
                    print("Scream! Wumpus killed.")
                    return {'Scream': True}
        
        return {}

    def get_neighbors(self, x, y):
        neighbors = []
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nx, ny = x + dx, y + dy
            if 0 <= nx < SIZE and 0 <= ny < SIZE:
                neighbors.append((nx, ny))
        return neighbors

    def display(self, reveal=False):
        print(f"Score: {self.score}")
        print("-" * (SIZE * 6 + 1))
        for y in range(SIZE - 1, -1, -1): # Print from top to bottom
            row_str = "|"
            for x in range(SIZE):
                cell_content = []
                if (x, y) == self.agent_pos:
                    cell_content.append("A")
                
                if reveal or (x, y) == self.agent_pos: # Simplified visibility for now
                    if (x, y) == self.wumpus_pos:
                        cell_content.append("W")
                    if (x, y) in self.pits:
                        cell_content.append("P")
                    if (x, y) == self.gold_pos:
                        cell_content.append("G")
                
                cell_str = "".join(cell_content)
                row_str += f"{cell_str:^5}|"
            print(row_str)
            print("-" * (SIZE * 6 + 1))

class Agent:
    def __init__(self):
        self.kb = {
            'visited': set(),
            'safe': {(0, 0)},
            'breeze': set(),
            'stench': set(),
            'potential_pit': set(),
            'potential_wumpus': set(),
            'confirmed_pit': set(),
            'confirmed_wumpus': None
        }
        self.pos = (0, 0)
        self.direction = 0 # 0: East, 1: North, 2: West, 3: South
        self.plan = [] # List of actions to execute
        self.has_gold = False
        self.arrow = True
        self.game_over = False

    def turn_to(self, target_dir):
        actions = []
        diff = (target_dir - self.direction) % 4
        if diff == 1:
            actions.append('TurnLeft')
        elif diff == 2:
            actions.append('TurnLeft')
            actions.append('TurnLeft')
        elif diff == 3:
            actions.append('TurnRight')
        return actions

    def get_neighbors(self, x, y):
        neighbors = []
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nx, ny = x + dx, y + dy
            if 0 <= nx < SIZE and 0 <= ny < SIZE:
                neighbors.append((nx, ny))
        return neighbors

    def infer(self):
        # Update safe cells based on lack of hazards
        # If a cell is visited and has no breeze, neighbors are safe from pits
        # If a cell is visited and has no stench, neighbors are safe from wumpus
        
        # Initialize potentials if not set (all unvisited are potential hazards initially)
        # Actually, let's do it positively:
        # A cell is safe if it is NOT a potential pit AND NOT a potential wumpus
        
        # Re-evaluate potentials
        all_cells = {(x, y) for x in range(SIZE) for y in range(SIZE)}
        
        # 1. Deduce safe cells from "No Breeze" and "No Stench"
        safe_from_pit = set()
        safe_from_wumpus = set()
        
        for x, y in self.kb['visited']:
            neighbors = self.get_neighbors(x, y)
            if (x, y) not in self.kb['breeze']:
                for n in neighbors: safe_from_pit.add(n)
            if (x, y) not in self.kb['stench']:
                for n in neighbors: safe_from_wumpus.add(n)
        
        # 2. Update confirmed hazards (Advanced inference)
        # If (x,y) has breeze, and all neighbors except one are known safe from pit, the last one IS a pit.
        for x, y in self.kb['breeze']:
            neighbors = self.get_neighbors(x, y)
            unknown_neighbors = [n for n in neighbors if n not in safe_from_pit]
            if len(unknown_neighbors) == 1:
                self.kb['confirmed_pit'].add(unknown_neighbors[0])
                
        # Same for Wumpus
        for x, y in self.kb['stench']:
            neighbors = self.get_neighbors(x, y)
            unknown_neighbors = [n for n in neighbors if n not in safe_from_wumpus]
            if len(unknown_neighbors) == 1:
                self.kb['confirmed_wumpus'] = unknown_neighbors[0]

        # 3. Combine to find definitely safe cells
        # A cell is safe if it is (SafeFromPit OR Visited) AND (SafeFromWumpus OR Visited OR WumpusDead)
        # Simplified: Safe = (SafeFromPit AND SafeFromWumpus)
        
        for cell in all_cells:
            if cell in self.kb['visited']:
                self.kb['safe'].add(cell)
                continue
            
            is_safe_pit = cell in safe_from_pit
            is_safe_wumpus = cell in safe_from_wumpus
            
            # If wumpus is confirmed elsewhere, this cell is safe from wumpus
            if self.kb['confirmed_wumpus'] and self.kb['confirmed_wumpus'] != cell:
                is_safe_wumpus = True
                
            if is_safe_pit and is_safe_wumpus:
                self.kb['safe'].add(cell)

    def bfs_to(self, target_cells):
        # Find path to any of the target_cells using only safe cells
        queue = [(self.pos, [])]
        visited = {self.pos}
        
        while queue:
            curr, path = queue.pop(0)
            if curr in target_cells:
                return path
            
            for nx, ny in self.get_neighbors(curr[0], curr[1]):
                if (nx, ny) in self.kb['safe'] and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append(((nx, ny), path + [(nx, ny)]))
        return None

    def act(self, percept):
        if self.game_over: return 'Climb'
        
        # Update KB
        self.kb['visited'].add(self.pos)
        if percept['Breeze']: self.kb['breeze'].add(self.pos)
        if percept['Stench']: self.kb['stench'].add(self.pos)
        if percept['Glitter']: self.has_gold = True; return 'Grab'
        if percept['Bump']: pass # Should handle wall bump if we didn't check bounds
        if percept['Scream']: self.kb['confirmed_wumpus'] = None # Wumpus dead
        
        self.infer()
        
        if self.plan:
            action = self.plan.pop(0)
            self.update_internal_state(action)
            return action
            
        # Decision Logic
        if self.has_gold:
            path = self.bfs_to({(0, 0)})
            if path:
                self.plan_path(path)
                return self.act(percept)
            else:
                return 'Climb' # Should be at 0,0 or stuck
        
        # Explore: Find nearest safe unvisited cell
        unvisited_safe = self.kb['safe'] - self.kb['visited']
        if unvisited_safe:
            path = self.bfs_to(unvisited_safe)
            if path:
                self.plan_path(path)
                return self.act(percept)
        
        # If no safe unvisited, try to kill Wumpus if known
        # If no safe unvisited, try to kill Wumpus if known
        if self.arrow and self.kb['confirmed_wumpus']:
            wx, wy = self.kb['confirmed_wumpus']
            # Find aligned safe cell
            best_spot = None
            min_dist = float('inf')
            
            for sx, sy in self.kb['safe']:
                if (sx == wx or sy == wy) and (sx, sy) != (wx, wy):
                    # Check if reachable
                    path = self.bfs_to({(sx, sy)})
                    if path is not None:
                        if len(path) < min_dist:
                            min_dist = len(path)
                            best_spot = (sx, sy)
            
            if best_spot:
                path = self.bfs_to({best_spot})
                self.plan_path(path)
                
                # Face Wumpus
                target_dir = 0
                if wx > best_spot[0]: target_dir = 0
                elif wx < best_spot[0]: target_dir = 2
                elif wy > best_spot[1]: target_dir = 1
                elif wy < best_spot[1]: target_dir = 3
                
                self.plan.extend(self.turn_to(target_dir))
                self.plan.append('Shoot')
                return self.act(percept)
            
        # If nothing else, go home
        path = self.bfs_to({(0, 0)})
        if path:
            self.plan_path(path)
            return self.act(percept)
            
        return 'Climb'

    def plan_path(self, path_cells):
        # Convert list of cells to actions
        curr_pos = self.pos
        curr_dir = self.direction
        
        for next_cell in path_cells:
            # Determine direction
            dx = next_cell[0] - curr_pos[0]
            dy = next_cell[1] - curr_pos[1]
            
            target_dir = 0
            if dx == 1: target_dir = 0
            elif dx == -1: target_dir = 2
            elif dy == 1: target_dir = 1
            elif dy == -1: target_dir = 3
            
            # Turn
            turn_actions = []
            diff = (target_dir - curr_dir) % 4
            if diff == 1: turn_actions.append('TurnLeft')
            elif diff == 2: turn_actions.append('TurnLeft'); turn_actions.append('TurnLeft')
            elif diff == 3: turn_actions.append('TurnRight')
            
            self.plan.extend(turn_actions)
            self.plan.append('Move')
            
            curr_dir = target_dir
            curr_pos = next_cell
            
    def update_internal_state(self, action):
        if action == 'TurnLeft':
            self.direction = (self.direction + 1) % 4
        elif action == 'TurnRight':
            self.direction = (self.direction - 1) % 4
        elif action == 'Move':
            dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1)][self.direction]
            self.pos = (self.pos[0] + dx, self.pos[1] + dy)
        elif action == 'Shoot':
            self.arrow = False


def run_simulation():
    num_simulations = 5
    total_score = 0
    
    for i in range(num_simulations):
        print(f"\n=== Simulation {i+1} ===")
        env = Environment()
        agent = Agent()
        
        print("World Layout (Hidden):")
        env.display(reveal=True)
        
        steps = 0
        while not env.game_over and steps < 100:
            percept = env.get_percept()
            # print(f"Step {steps}: Pos {env.agent_pos}, Percept {percept}") # Reduce verbosity for multiple runs
            
            action = agent.act(percept)
            # print(f"Action: {action}")
            
            if action == 'Climb' and env.agent_pos == (0,0):
                env.execute_action(action)
                break
                
            result = env.execute_action(action)
            steps += 1
            
        print(f"Game Over. Final Score: {env.score}")
        total_score += env.score
        env.display(reveal=True)
        
    print(f"\nAverage Score over {num_simulations} runs: {total_score / num_simulations}")


import tkinter as tk

class WumpusGUI:
    def __init__(self, master):
        self.master = master
        self.master.title("Wumpus World")
        self.env = Environment()
        self.cell_size = 100
        self.canvas = tk.Canvas(master, width=SIZE * self.cell_size, height=SIZE * self.cell_size)
        self.canvas.pack()
        
        self.status_label = tk.Label(master, text="Score: 0 | Action: Start")
        self.status_label.pack()
        
        self.info_label = tk.Label(master, text="Controls: Arrows=Move/Turn, G=Grab, C=Climb, S=Shoot")
        self.info_label.pack()
        
        self.master.bind("<Up>", self.move_forward)
        self.master.bind("<Left>", self.turn_left)
        self.master.bind("<Right>", self.turn_right)
        self.master.bind("g", self.grab)
        self.master.bind("c", self.climb)
        self.master.bind("s", self.shoot)
        
        self.draw_grid()

    def draw_grid(self):
        self.canvas.delete("all")
        for y in range(SIZE):
            for x in range(SIZE):
                # Invert Y for display (0,0 is bottom-left in logic, but top-left in Tkinter usually)
                # Let's map logic (x,y) to canvas (cx, cy)
                # Logic (0,0) -> Bottom-Left
                cx = x * self.cell_size
                cy = (SIZE - 1 - y) * self.cell_size
                
                # Draw Cell
                self.canvas.create_rectangle(cx, cy, cx + self.cell_size, cy + self.cell_size, fill="white", outline="black")
                
                # Draw Content (God Mode for debugging/visualization, or Fog of War?)
                # User asked to "show me how it works", implying visibility is good.
                # Let's show hazards faintly and Agent clearly.
                
                text_items = []
                if (x, y) == self.env.agent_pos:
                    # Draw Agent Arrow
                    center_x, center_y = cx + self.cell_size/2, cy + self.cell_size/2
                    self.draw_agent(center_x, center_y, self.env.agent_dir)
                
                if (x, y) == self.env.wumpus_pos:
                    text_items.append("W")
                if (x, y) in self.env.pits:
                    text_items.append("P")
                if (x, y) == self.env.gold_pos:
                    text_items.append("G")
                    
                # Percepts (Breeze/Stench) - visible only if visited? 
                # For "show how it works", let's show everything.
                
                self.canvas.create_text(cx + self.cell_size/2, cy + self.cell_size/2 + 20, text="".join(text_items), fill="red")
                
        self.status_label.config(text=f"Score: {self.env.score}")
        
        if self.env.game_over:
            self.canvas.create_text(SIZE * self.cell_size / 2, SIZE * self.cell_size / 2, text="GAME OVER", font=("Arial", 30), fill="red")

    def draw_agent(self, x, y, direction):
        # 0: East, 1: North, 2: West, 3: South
        arrow_len = 20
        if direction == 0: # East
            points = [x - arrow_len, y - arrow_len, x + arrow_len, y, x - arrow_len, y + arrow_len]
        elif direction == 1: # North
            points = [x - arrow_len, y + arrow_len, x, y - arrow_len, x + arrow_len, y + arrow_len]
        elif direction == 2: # West
            points = [x + arrow_len, y - arrow_len, x - arrow_len, y, x + arrow_len, y + arrow_len]
        elif direction == 3: # South
            points = [x - arrow_len, y - arrow_len, x, y + arrow_len, x + arrow_len, y - arrow_len]
        self.canvas.create_polygon(points, fill="blue")

    def move_forward(self, event):
        if not self.env.game_over:
            self.env.execute_action('Move')
            self.draw_grid()

    def turn_left(self, event):
        if not self.env.game_over:
            self.env.execute_action('TurnLeft')
            self.draw_grid()

    def turn_right(self, event):
        if not self.env.game_over:
            self.env.execute_action('TurnRight')
            self.draw_grid()

    def grab(self, event):
        if not self.env.game_over:
            self.env.execute_action('Grab')
            self.draw_grid()

    def climb(self, event):
        if not self.env.game_over:
            self.env.execute_action('Climb')
            self.draw_grid()
            if self.env.game_over:
                print(f"Game Over! Final Score: {self.env.score}")

    def shoot(self, event):
        if not self.env.game_over:
            self.env.execute_action('Shoot')
            self.draw_grid()

def run_interactive():
    root = tk.Tk()
    app = WumpusGUI(root)
    root.mainloop()

def run_web_server():
    """Starts the Flask web server from app.py and opens the browser."""
    # Import and run the Flask app defined in app.py
    try:
        from app import app as flask_app
    except ImportError:
        print("ERROR: Could not import app.py. Make sure Flask is installed:")
        print("       pip install flask")
        return

    port = 5000
    url = f"http://localhost:{port}"

    print()
    print("=" * 45)
    print("  Wumpus World Web Server")
    print(f"  Local:  {url}")
    print("  Press CTRL+C to stop the server")
    print("=" * 45)

    # Open the browser after a short delay (gives the server time to start)
    def open_browser():
        import time
        time.sleep(1.2)
        webbrowser.open(url)

    threading.Thread(target=open_browser, daemon=True).start()

    # Run Flask (blocking)
    flask_app.run(debug=False, port=port)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == 'ui':
        run_interactive()
    elif len(sys.argv) > 1 and sys.argv[1] == 'web':
        run_web_server()
    else:
        print()
        print("  ╔══════════════════════════════╗")
        print("  ║       WUMPUS WORLD           ║")
        print("  ╠══════════════════════════════╣")
        print("  ║  1. AI Simulation (terminal) ║")
        print("  ║  2. Interactive UI (Tkinter) ║")
        print("  ║  3. Web Server  ← localhost  ║")
        print("  ║  4. Exit                     ║")
        print("  ╚══════════════════════════════╝")
        print()
        choice = input("  Enter 1, 2, 3, or 4: ").strip()
        if choice == '2':
            run_interactive()
        elif choice == '3':
            run_web_server()
        elif choice == '4':
            print("Exiting...")
            sys.exit()
        else:
            run_simulation()
