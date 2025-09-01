import pyautogui
import time
import json
import subprocess
import os
from typing import List, Dict, Any
from google import genai
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

class AIAutoDrawer:
    def __init__(self, canvas_x=200, canvas_y=200, canvas_width=1522, canvas_height=565):
        """
        Initialize the AI Auto Drawer
        
        Args:
            canvas_x, canvas_y: Top-left corner of drawing area in MS Paint
            canvas_width, canvas_height: Size of drawing area
        """
        self.canvas_x = canvas_x
        self.canvas_y = canvas_y
        self.canvas_width = canvas_width
        self.canvas_height = canvas_height
        
        # Safety settings for pyautogui
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1
        
        print(f"Drawing area: ({canvas_x}, {canvas_y}) to ({canvas_x + canvas_width}, {canvas_y + canvas_height})")
    
    def open_ms_paint(self):
        """Open MS Paint application"""
        try:
            subprocess.Popen("mspaint.exe")
            time.sleep(3)  # Wait for MS Paint to load
            print("MS Paint opened successfully!")
            
            # Maximize window for consistent coordinates
            pyautogui.hotkey('ctrl', 'pageup')
            time.sleep(1)
            pyautogui.press('p')
            return True
        except Exception as e:
            print(f"Error opening MS Paint: {e}")
            return False
    
    def get_drawing_instructions_from_gemini(self, user_prompt: str, api_key: str) -> List[Dict]:
        """
        Get drawing instructions from Gemini AI
        
        Args:
            user_prompt: What the user wants to draw
            api_key: Gemini API key
            
        Returns:
            List of drawing instructions
        """
        
        system_prompt = f"""You are an expert 2D drawing instructor that converts text descriptions of 2D images into precise drawing commands for MS Paint, aiming for near-perfect accuracy and fidelity to the user's request.

CRITICAL REQUIREMENTS:
1. Return ONLY a valid JSON array - no explanations, no markdown, no extra text.
2. Canvas boundaries: X from {self.canvas_x} to {self.canvas_x + self.canvas_width}, Y from {self.canvas_y} to {self.canvas_y + self.canvas_height}.
3. Start every drawing path with a "move" action to position the cursor.
4. Use "drag" actions to draw continuous lines; approximate curves and rounded shapes by using multiple short "drag" segments to create smooth 2D curves.
5. Create simple but highly recognizable 2D images with clean, connected lines, ensuring the drawing closely matches the user's description.
6. No limit on the number of steps; use as many as necessary to achieve a clear, accurate, and detailed 2D image.
7. Ensure all coordinates are within canvas boundaries.
8. Optimize for clarity and precision, avoiding unnecessary actions or overlapping lines.

ACTIONS AVAILABLE:
- "move": Move cursor to position (x, y) without drawing.
- "drag": Draw a line from current position to (x, y).
- "click": Single click at position (x, y) for precise points or small details.

DRAWING STRATEGY:
- Break complex 2D shapes into simple, connected lines for clarity.
- Draw outlines first, then add internal details and embellishments.
- Keep paths continuous wherever possible to minimize gaps or breaks.
- Use integer coordinates only for compatibility with MS Paint.
- Ensure the first action of every path is "move" to avoid unintended lines.
- Scale and position the drawing to fit well within the canvas, using the center ({self.canvas_x + self.canvas_width//2}, {self.canvas_y + self.canvas_height//2}) as a reference for symmetry.
- Prioritize accuracy by carefully interpreting the user's description, including shape, size, and relative positioning.
- Add details sparingly to maintain simplicity while ensuring recognizability.
- Avoid redundant actions; combine lines where possible without sacrificing precision.
- For curves (e.g., circles, arcs, rounded objects, or curved 2D features), approximate them by drawing many short connected "drag" segments for smoothness.

COORDINATE SYSTEM:
- Origin: ({self.canvas_x}, {self.canvas_y}) = top-left of canvas
- Max bounds: ({self.canvas_x + self.canvas_width}, {self.canvas_y + self.canvas_height}) = bottom-right
- Center: ({self.canvas_x + self.canvas_width//2}, {self.canvas_y + self.canvas_height//2})

EXAMPLE - Drawing a simple 2D house:
[
{{"action": "move", "x": {self.canvas_x + 100}, "y": {self.canvas_y + 200}}},
{{"action": "drag", "x": {self.canvas_x + 300}, "y": {self.canvas_y + 200}}},
{{"action": "drag", "x": {self.canvas_x + 300}, "y": {self.canvas_y + 350}}},
{{"action": "drag", "x": {self.canvas_x + 100}, "y": {self.canvas_y + 350}}},
{{"action": "drag", "x": {self.canvas_x + 100}, "y": {self.canvas_y + 200}}},
{{"action": "move", "x": {self.canvas_x + 100}, "y": {self.canvas_y + 200}}},
{{"action": "drag", "x": {self.canvas_x + 200}, "y": {self.canvas_y + 100}}},
{{"action": "drag", "x": {self.canvas_x + 300}, "y": {self.canvas_y + 200}}}
]

USER REQUEST: "{user_prompt}"

Generate drawing instructions as a JSON array with as many steps as necessary to create a clear, accurate, and near-perfect 2D image that closely matches the user's description, including smooth curves and rounded features approximated with multiple short connected "drag" segments."""



        try:
            # Use the official GenAI Python client to call generate_content
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=system_prompt
            )
            print(system_prompt+"\n\n\n\n")
            # Get the response text
            text_response = getattr(response, 'text', str(response)).strip()
            
            # Clean up the response - remove any markdown or extra formatting
            if text_response.startswith('```json'):
                text_response = text_response[7:]
            elif text_response.startswith('```'):
                text_response = text_response[3:]
            
            if text_response.endswith('```'):
                text_response = text_response[:-3]
            
            # Remove any leading/trailing whitespace and newlines
            text_response = text_response.strip()
            
            # Try to find JSON array in the response
            start_bracket = text_response.find('[')
            end_bracket = text_response.rfind(']')
            
            if start_bracket != -1 and end_bracket != -1 and end_bracket > start_bracket:
                json_text = text_response[start_bracket:end_bracket + 1]
            else:
                json_text = text_response
            
            # Parse the JSON
            instructions = json.loads(json_text)
            
            # Validate instructions
            if not isinstance(instructions, list):
                raise ValueError("Response is not a list")
            
            # Validate each instruction
            valid_instructions = []
            for inst in instructions:
                if isinstance(inst, dict) and 'action' in inst and 'x' in inst and 'y' in inst:
                    # Ensure coordinates are within bounds
                    x = max(self.canvas_x, min(int(inst['x']), self.canvas_x + self.canvas_width))
                    y = max(self.canvas_y, min(int(inst['y']), self.canvas_y + self.canvas_height))
                    valid_instructions.append({
                        'action': inst['action'],
                        'x': x,
                        'y': y
                    })
            
            if valid_instructions:
                print(f"Generated {len(valid_instructions)} drawing instructions")
                return valid_instructions
            else:
                raise ValueError("No valid instructions found")

        except json.JSONDecodeError as e:
            print(f"JSON parsing error: {e}")
            print(f"Raw response: {text_response[:200]}...")
            return self.get_fallback_instructions(user_prompt)
        except Exception as e:
            print(f"Error getting instructions from Gemini: {e}")
            return self.get_fallback_instructions(user_prompt)
    
    def get_fallback_instructions(self, user_prompt: str) -> List[Dict]:
        """
        Fallback drawing instructions when API fails
        """
        print("Using fallback instructions...")
        
        # Simple house drawing as fallback
        if "house" in user_prompt.lower():
            return [
                {"action": "move", "x": self.canvas_x + 200, "y": self.canvas_y + 300},
                {"action": "drag", "x": self.canvas_x + 400, "y": self.canvas_y + 300},
                {"action": "drag", "x": self.canvas_x + 400, "y": self.canvas_y + 200},
                {"action": "drag", "x": self.canvas_x + 200, "y": self.canvas_y + 200},
                {"action": "drag", "x": self.canvas_x + 200, "y": self.canvas_y + 300},
                # Roof
                {"action": "move", "x": self.canvas_x + 200, "y": self.canvas_y + 200},
                {"action": "drag", "x": self.canvas_x + 300, "y": self.canvas_y + 100},
                {"action": "drag", "x": self.canvas_x + 400, "y": self.canvas_y + 200},
                # Door
                {"action": "move", "x": self.canvas_x + 280, "y": self.canvas_y + 300},
                {"action": "drag", "x": self.canvas_x + 280, "y": self.canvas_y + 250},
                {"action": "drag", "x": self.canvas_x + 320, "y": self.canvas_y + 250},
                {"action": "drag", "x": self.canvas_x + 320, "y": self.canvas_y + 300}
            ]
        
        # Simple circle as default fallback
        return [
            {"action": "move", "x": self.canvas_x + 300, "y": self.canvas_y + 250},
            {"action": "drag", "x": self.canvas_x + 350, "y": self.canvas_y + 300},
            {"action": "drag", "x": self.canvas_x + 300, "y": self.canvas_y + 350},
            {"action": "drag", "x": self.canvas_x + 250, "y": self.canvas_y + 300},
            {"action": "drag", "x": self.canvas_x + 300, "y": self.canvas_y + 250}
        ]
    
    def execute_drawing_instructions(self, instructions: List[Dict]):
        """
        Execute the drawing instructions in MS Paint
        
        Args:
            instructions: List of drawing instruction dictionaries
        """
        print(f"Executing {len(instructions)} drawing instructions...")
        # Click on canvas first to ensure focus
        pyautogui.click(self.canvas_x + 100, self.canvas_y + 100)
        time.sleep(0.5)
        
        for i, step in enumerate(instructions):
            try:
                action = step.get('action', 'move')
                x = int(step.get('x', self.canvas_x))
                y = int(step.get('y', self.canvas_y))
                
                # Ensure coordinates are within canvas bounds
                x = max(self.canvas_x, min(x, self.canvas_x + self.canvas_width))
                y = max(self.canvas_y, min(y, self.canvas_y + self.canvas_height))
                
                print(f"Step {i+1}: {action} to ({x}, {y})")
                
                if action == 'move':
                    pyautogui.moveTo(x, y, duration=0.1)
                elif action == 'drag':
                    pyautogui.dragTo(x, y, duration=0.15, button='left')
                elif action == 'click':
                    pyautogui.click(x, y)
                
                time.sleep(0.1)  # Small delay between actions
                
            except Exception as e:
                print(f"Error executing step {i+1}: {e}")
                continue
        
        print("Drawing completed!")
    
    def calibrate_coordinates(self):
        """
        Help user calibrate the drawing area coordinates
        """
        print("\n=== COORDINATE CALIBRATION ===")
        print("This will help you find the correct drawing area coordinates.")
        print("Move your mouse to the TOP-LEFT corner of the MS Paint canvas and press Enter:")
        input()
        
        x1, y1 = pyautogui.position()
        print(f"Top-left corner recorded: ({x1}, {y1})")
        
        print("Now move your mouse to the BOTTOM-RIGHT corner of the drawing area and press Enter:")
        input()
        
        x2, y2 = pyautogui.position()
        print(f"Bottom-right corner recorded: ({x2}, {y2})")
        
        width = x2 - x1
        height = y2 - y1
        
        print(f"\nRecommended settings:")
        print(f"canvas_x = {x1}")
        print(f"canvas_y = {y1}")
        print(f"canvas_width = {width}")
        print(f"canvas_height = {height}")
        
        return x1, y1, width, height

def main():
    print("🎨 AI Auto Drawer - Draw anything with AI!")
    print("=" * 50)
    
    # Initialize drawer
    drawer = AIAutoDrawer()
    
    while True:
        print("\nOptions:")
        print("1. Draw something")
        print("2. Calibrate coordinates")
        print("3. Test with MS Paint")
        print("4. Exit")
        
        choice = input("\nChoose option (1-4): ").strip()
        
        if choice == "1":
            # Get user input
            user_prompt = input("\nWhat would you like to draw? ").strip()
            if not user_prompt:
                print("Please enter something to draw!")
                continue
            
            # Get drawing instructions - use environment variable if available
            if GEMINI_API_KEY:
                print("Using Gemini API key from environment...")
                instructions = drawer.get_drawing_instructions_from_gemini(user_prompt, GEMINI_API_KEY)
            else:
                # Allow manual entry as fallback
                api_key = input("Enter your Gemini API key (or press Enter for fallback): ").strip()
                if api_key:
                    instructions = drawer.get_drawing_instructions_from_gemini(user_prompt, api_key)
                else:
                    instructions = drawer.get_fallback_instructions(user_prompt)
            
            if not instructions:
                print("Failed to get drawing instructions!")
                continue
            
            # Confirm before drawing
            print(f"\nReady to draw: '{user_prompt}'")
            input("Press Enter to start drawing (or Ctrl+C to cancel)...")
            drawer.open_ms_paint()
            time.sleep(2)
            # Execute drawing
            drawer.execute_drawing_instructions(instructions)
            
        elif choice == "2":
            # Calibrate coordinates
            x, y, w, h = drawer.calibrate_coordinates()
            
            # Update drawer settings
            response = input(f"\nUpdate drawer settings with these coordinates? (y/n): ").lower()
            if response == 'y':
                drawer.canvas_x = x
                drawer.canvas_y = y
                drawer.canvas_width = w
                drawer.canvas_height = h
                print("Coordinates updated!")
        
        elif choice == "3":
            # Open MS Paint for testing
            print("Opening MS Paint...")
            drawer.open_ms_paint()
            
        elif choice == "4":
            print("Goodbye! 🎨")
            break
            
        else:
            print("Invalid choice! Please enter 1-4.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgram interrupted by user. Goodbye! 🎨")
    except Exception as e:
        print(f"\nUnexpected error: {e}")