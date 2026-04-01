#!/usr/bin/env python3
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os

# Color constants (Kilo Code brand)
DARK = HexColor('#1a1a18')
YELLOW = HexColor('#FAF74F')
BLUE = HexColor('#087bc9')
WHITE = HexColor('#FFFFFF')
LIGHT_BG = HexColor('#F5F5F3')
MUTED_WHITE = HexColor('#CCCCCC')
MUTED_DARK = HexColor('#666660')

# Setup directory and font
CAROUSELS_DIR = 'public/carousels'
os.makedirs(CAROUSELS_DIR, exist_ok=True)

# Register fonts - try JetBrains Mono, fallback to system fonts
try:
    # Try to register JetBrains Mono if available
    jbm_regular = '/System/Library/Fonts/Monaco.ttf'  # Fallback to Monaco on macOS
    if os.path.exists('/usr/share/fonts/truetype/jetbrains/JetBrainsMono-Regular.ttf'):
        jbm_regular = '/usr/share/fonts/truetype/jetbrains/JetBrainsMono-Regular.ttf'
    elif os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'):
        jbm_regular = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
    
    pdfmetrics.registerFont(TTFont('Mono', jbm_regular))
    
    # Try bold/medium version
    jbm_bold = '/System/Library/Fonts/Monaco.ttf'  # Same fallback
    if os.path.exists('/usr/share/fonts/truetype/jetbrains/JetBrainsMono-Medium.ttf'):
        jbm_bold = '/usr/share/fonts/truetype/jetbrains/JetBrainsMono-Medium.ttf'
    elif os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'):
        jbm_bold = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'
    
    pdfmetrics.registerFont(TTFont('MonoBold', jbm_bold))
    print("Fonts registered successfully")
except Exception as e:
    print(f"Font registration failed: {e}")
    print("Using default fonts")

# Canvas setup
filename = 'ai-adoption-committee-carousel.pdf'
output_path = os.path.join(CAROUSELS_DIR, filename)
SIZE = 540
c = canvas.Canvas(output_path, pagesize=(SIZE, SIZE))

def wrap_text(c, text, x, y, max_width, font, size, color, line_height=16):
    """Helper to wrap text manually since ReportLab doesn't auto-wrap"""
    c.setFont(font, size)
    c.setFillColor(color)
    words = text.split()
    lines = []
    current = ''
    
    for word in words:
        test = (current + ' ' + word).strip()
        if c.stringWidth(test, font, size) < max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    
    if current:
        lines.append(current)
    
    for i, line in enumerate(lines):
        c.drawString(x, y - i * line_height, line)
    
    return len(lines) * line_height

def draw_eyebrow(c, text, x, y, color):
    """Draw small uppercase eyebrow text"""
    c.setFont('Mono', 16)
    c.setFillColor(color)
    c.drawString(x, y, text.upper())

def draw_watermark(c, color=DARK):
    """Draw bottom-right watermark"""
    c.setFont('Mono', 14)
    c.setFillAlpha(0.3)
    c.setFillColor(color)
    c.drawRightString(SIZE - 15, 15, "Kilo.ai")
    c.setFillAlpha(1.0)

def card(c, x, y, w, h, bg_color, num, title, body_text):
    """Draw a numbered card block"""
    # Card background
    c.setFillColor(bg_color)
    c.roundRect(x, y, w, h, 8, fill=1, stroke=0)
    
    # Number
    c.setFont('MonoBold', 16)
    c.setFillColor(BLUE)
    c.drawString(x + 15, y + h - 25, num)
    
    # Title
    c.setFont('MonoBold', 20)
    c.setFillColor(DARK)
    c.drawString(x + 15, y + h - 48, title)
    
    # Body
    wrap_text(c, body_text, x + 15, y + h - 70, w - 30, 'Mono', 16, MUTED_DARK, line_height=18)

def bullet_item(c, text, x, y, dot_color, text_color, size=20):
    """Draw a bullet point item"""
    c.setFillColor(dot_color)
    c.circle(x + 6, y + 8, 6, fill=1, stroke=0)
    wrap_text(c, text, x + 28, y, 370, 'Mono', size, text_color, line_height=28)

# Slide 1: Hey Leaders (Blue background)
c.setFillColor(BLUE)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

# No eyebrow text for first slide

c.setFont('MonoBold', 42)
c.setFillColor(WHITE)
c.drawString(30, SIZE - 80, "Hey")

c.setFillColor(YELLOW)
c.drawString(30, SIZE - 130, "Engineering Leaders")
c.drawString(30, SIZE - 180, "and CISOs")

c.setFont('Mono', 18)
c.setFillColor(MUTED_WHITE)
wrap_text(c, 'We need to talk about the AI chaos happening under your nose right now.', 30, SIZE - 280, 480, 'Mono', 18, MUTED_WHITE, line_height=24)

c.setFont('MonoBold', 18)
c.setFillColor(WHITE)
wrap_text(c, 'This is going to be uncomfortable, but you need to hear it.', 30, SIZE - 340, 480, 'MonoBold', 18, WHITE, line_height=24)

draw_watermark(c, WHITE)
c.showPage()

# Slide 2: Wake Up Call (Dark background)
c.setFillColor(DARK)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

draw_eyebrow(c, "Wake Up Call", 30, SIZE - 60, MUTED_WHITE)

c.setFont('MonoBold', 36)
c.setFillColor(WHITE)
c.drawString(30, SIZE - 120, "Your developers are")
c.drawString(30, SIZE - 160, "running")

c.setFillColor(YELLOW)
c.drawString(30, SIZE - 200, "rogue AI agents")
c.drawString(30, SIZE - 240, "right now")

c.setFont('Mono', 18)
c.setFillColor(MUTED_WHITE)
wrap_text(c, 'While you\'re forming committees, they\'ve already given autonomous agents access to your production systems.', 30, SIZE - 300, 480, 'Mono', 18, MUTED_WHITE, line_height=24)

draw_watermark(c, WHITE)
c.showPage()

# Slide 3: Real Story (Yellow background)
c.setFillColor(YELLOW)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

draw_eyebrow(c, "Real Story", 30, SIZE - 60, HexColor('#666640'))

c.setFont('MonoBold', 34)
c.setFillColor(DARK)
c.drawString(30, SIZE - 120, "I asked 4 developers")
c.drawString(30, SIZE - 160, "what tools they use")
c.drawString(30, SIZE - 200, "daily")

# Quote block
quote_y = SIZE - 260
c.setStrokeColor(DARK)
c.setLineWidth(3)
c.line(30, quote_y + 15, 30, quote_y - 50)

c.setFont('Mono', 18)
c.setFillColor(DARK)
wrap_text(c, 'One was running Devin on autonomous coding tasks. Another had given his GitHub account over to OpenClaw.', 45, quote_y, 460, 'Mono', 18, DARK, line_height=22)

c.setFont('Mono', 18)
wrap_text(c, "Four developers. Four different AI agents. Zero IT oversight. This is at a Fortune 100 company with \"security requirements.\"", 30, SIZE - 370, 480, 'Mono', 18, HexColor('#4D4D26'), line_height=22)

draw_watermark(c, DARK)
c.showPage()

# Slide 4: The Damage (White background)
c.setFillColor(WHITE)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

draw_eyebrow(c, "The Damage", 30, SIZE - 60, MUTED_DARK)

c.setFont('MonoBold', 36)
c.setFillColor(DARK)
wrap_text(c, '"Let\'s think about it more" backfired spectacularly', 30, SIZE - 120, 480, 'MonoBold', 36, DARK, line_height=42)

c.setFont('MonoBold', 18)
c.setFillColor(DARK)
c.drawString(30, SIZE - 230, "Shadow AI everywhere:")
c.setFont('Mono', 18)
c.setFillColor(MUTED_DARK)
wrap_text(c, "Agents writing code, running tests, pushing changes—all with zero governance or security review.", 30, SIZE - 260, 480, 'Mono', 18, MUTED_DARK, line_height=22)

c.setFont('MonoBold', 18)
c.setFillColor(DARK)
c.drawString(30, SIZE - 340, "You're flying blind:")
c.setFont('Mono', 18)
c.setFillColor(MUTED_DARK)
wrap_text(c, "No idea which agents are running, what access they have, or what decisions they're making in your systems.", 30, SIZE - 370, 480, 'Mono', 18, MUTED_DARK, line_height=22)

draw_watermark(c, DARK)
c.showPage()

# Slide 5: The Truth (Dark background)
c.setFillColor(DARK)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

draw_eyebrow(c, "The Truth", 30, SIZE - 60, MUTED_WHITE)

c.setFont('MonoBold', 36)
c.setFillColor(YELLOW)
wrap_text(c, "You're not choosing between AI agents vs. no AI agents", 30, SIZE - 120, 480, 'MonoBold', 36, YELLOW, line_height=42)

c.setFont('Mono', 18)
c.setFillColor(MUTED_WHITE)
wrap_text(c, "You're choosing between AI agents you control vs. AI agents you don't even know about.", 30, SIZE - 280, 480, 'Mono', 18, MUTED_WHITE, line_height=24)

c.setFont('MonoBold', 18)
c.setFillColor(WHITE)
wrap_text(c, "Your committee isn't preventing risk—it's creating it.", 30, SIZE - 350, 480, 'MonoBold', 18, WHITE, line_height=24)

draw_watermark(c, WHITE)
c.showPage()

# Slide 6: Stop The Bleeding (Blue background)
c.setFillColor(BLUE)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

draw_eyebrow(c, "Stop The Bleeding", 30, SIZE - 60, MUTED_WHITE)

c.setFont('MonoBold', 32)
c.setFillColor(WHITE)
wrap_text(c, "How to regain control in 30 days", 30, SIZE - 120, 480, 'MonoBold', 32, WHITE, line_height=36)

# Bullet points - proper spacing and smaller text
bullet_y = SIZE - 180
spacing = 50  # Better spacing between bullets

# Bullet 1
c.setFillColor(YELLOW)
c.circle(44, bullet_y + 5, 3, fill=1, stroke=0)
c.setFont('MonoBold', 14)
c.setFillColor(YELLOW)
audit_text = "Audit now:"
c.drawString(54, bullet_y, audit_text)
audit_width = c.stringWidth(audit_text, 'MonoBold', 14)
c.setFont('Mono', 14)
c.setFillColor(MUTED_WHITE)
c.drawString(54 + audit_width + 10, bullet_y, "Find out what agents your team is")
c.drawString(54 + audit_width + 10, bullet_y - 16, "already using")

# Bullet 2  
c.setFillColor(YELLOW)
c.circle(44, bullet_y - spacing + 5, 3, fill=1, stroke=0)
c.setFont('MonoBold', 14)
c.setFillColor(YELLOW)
pick_text = "Pick 2 agents:"
c.drawString(54, bullet_y - spacing, pick_text)
pick_width = c.stringWidth(pick_text, 'MonoBold', 14)
c.setFont('Mono', 14)
c.setFillColor(MUTED_WHITE)
c.drawString(54 + pick_width + 10, bullet_y - spacing, "Give them official approval")

# Bullet 3
c.setFillColor(YELLOW)
c.circle(44, bullet_y - (spacing * 2) + 5, 3, fill=1, stroke=0)
c.setFont('MonoBold', 14)
c.setFillColor(YELLOW)
visibility_text = "Get visibility:"
c.drawString(54, bullet_y - (spacing * 2), visibility_text)
visibility_width = c.stringWidth(visibility_text, 'MonoBold', 14)
c.setFont('Mono', 14)
c.setFillColor(MUTED_WHITE)
c.drawString(54 + visibility_width + 10, bullet_y - (spacing * 2), "Deploy management tools")

# Bullet 4
c.setFillColor(YELLOW)
c.circle(44, bullet_y - (spacing * 3) + 5, 3, fill=1, stroke=0)
c.setFont('MonoBold', 14)
c.setFillColor(YELLOW)
kill_text = "Kill shadow IT:"
c.drawString(54, bullet_y - (spacing * 3), kill_text)
kill_width = c.stringWidth(kill_text, 'MonoBold', 14)
c.setFont('Mono', 14)
c.setFillColor(MUTED_WHITE)
c.drawString(54 + kill_width + 10, bullet_y - (spacing * 3), "Shut down the rest")

draw_watermark(c, WHITE)
c.showPage()

# Slide 7: Your Move (Dark background)
c.setFillColor(DARK)
c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)

draw_eyebrow(c, "Your Move", 30, SIZE - 60, MUTED_WHITE)

c.setFont('MonoBold', 36)
c.setFillColor(WHITE)
wrap_text(c, "Every day you wait, the shadow AI problem gets worse", 30, SIZE - 120, 480, 'MonoBold', 36, WHITE, line_height=42)

c.setFont('Mono', 18)
c.setFillColor(MUTED_WHITE)
wrap_text(c, "Your developers won't wait for perfect governance. They'll use what works.", 30, SIZE - 260, 480, 'Mono', 18, MUTED_WHITE, line_height=22)

c.setFont('MonoBold', 18)
c.setFillColor(YELLOW)
wrap_text(c, "The question is: Will you be the one who gave it to them?", 30, SIZE - 320, 480, 'MonoBold', 18, YELLOW, line_height=22)

# CTA Button
button_x, button_y = 100, SIZE - 420
button_w, button_h = 340, 50

c.setFillColor(YELLOW)
c.roundRect(button_x, button_y, button_w, button_h, 6, fill=1, stroke=0)

c.setFont('MonoBold', 18)
c.setFillColor(DARK)
text_width = c.stringWidth("Get Ahead of This", 'MonoBold', 18)
text_x = button_x + (button_w - text_width) / 2
text_y = button_y + (button_h - 18) / 2
c.drawString(text_x, text_y, "Get Ahead of This")

draw_watermark(c, WHITE)

# Save the PDF
c.save()
print(f"PDF saved to: {output_path}")