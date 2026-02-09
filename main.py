from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import yaml
from pathlib import Path

app = Flask(__name__)
CORS(app)  # Allow frontend to access

# Load projects config
config_path = Path(__file__).parent / 'projects_config.yaml'

def load_config():
    """Load projects configuration"""
    if not config_path.exists():
        return {}
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

@app.route('/')
def home():
    return jsonify({
        "service": "Multi-Project Standup API",
        "version": "1.0.0",
        "endpoints": {
            "/api/project-config": "Get project configuration for webform",
            "/api/submit-standup": "Submit daily standup report"
        }
    })

@app.route('/api/project-config', methods=['GET'])
def get_project_config():
    """Get project configuration for webform"""
    project_id = request.args.get('project')
    
    if not project_id:
        return jsonify({"error": "Missing project parameter"}), 400
    
    config = load_config()
    projects = config.get('projects', {})
    
    if project_id not in projects:
        return jsonify({"error": f"Project '{project_id}' not found"}), 404
    
    project = projects[project_id]
    
    # Only return public info (no passwords!)
    return jsonify({
        "project_id": project_id,
        "project_name": project.get('name', project_id),
        "webhook_url": project.get('webhook_url', ''),
        "fields": project.get('form_fields', [
            "Name",
            "Date", 
            "Yesterday",
            "Today",
            "OnTrack",
            "Blockers"
        ])
    })

@app.route('/api/submit-standup', methods=['POST'])
def submit_standup():
    """Submit daily standup report"""
    data = request.json
    
    project_id = data.get('project')
    if not project_id:
        return jsonify({"error": "Missing project"}), 400
    
    config = load_config()
    projects = config.get('projects', {})
    
    if project_id not in projects:
        return jsonify({"error": f"Project '{project_id}' not found"}), 404
    
    project = projects[project_id]
    bot_token = config.get('bot', {}).get('token')
    chat_id = project.get('telegram', {}).get('chat_id')
    topic_id = project.get('telegram', {}).get('topics', {}).get('daily_meeting')
    
    # Format message
    name = data.get('name', 'Anonymous')
    date = data.get('date', '')
    yesterday = data.get('yesterday', '')
    today = data.get('today', '')
    on_track = data.get('onTrack', 'Yes')
    blockers = data.get('blockers', 'None')
    
    status_icon = "🟢" if on_track.lower() in ['yes', 'đúng', 'có'] else "🔴"
    
    message = f"""📋 <b>DAILY STANDUP - {name.upper()}</b>
📅 {date}

<b>Hôm qua làm gì:</b>
{yesterday}

<b>Hôm nay làm gì:</b>
{today}

<b>Đúng tiến độ:</b> {status_icon} {on_track}

<b>Vướng mắc:</b>
{blockers if blockers else 'Không có'}"""
    
    # Send to Telegram
    import requests
    
    telegram_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    telegram_data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    
    if topic_id:
        telegram_data["message_thread_id"] = topic_id
    
    try:
        response = requests.post(telegram_url, json=telegram_data, timeout=10)
        response.raise_for_status()
        
        return jsonify({
            "success": True,
            "message": "Report submitted successfully!"
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy"})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
