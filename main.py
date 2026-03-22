from flask import Flask, request, render_template_string, redirect, session, jsonify
import requests
import json
import os
import random
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'J4J_SUPER_SECRET_KEY_123'

# --- ⚙️ Configuration ---
CLIENT_ID = '1484897480482095164'
CLIENT_SECRET = 'Uy-a-Y7Xgyd264EzZHsTsXn2pP3F0ntr'
BOT_TOKEN = 'MTQ4NDg5NzQ4MDQ4MjA5NTE2NA.G3ksTG.C0q29fyhSXfQbu9oqgro3p8nfboS0erL96wif0'
REDIRECT_URI = 'http://57.129.119.158:25575/callback'
TOKENS_FILE = 'tokens.txt'
DB_FILE = 'database.json'
ORDERS_FILE = 'orders.json'

# --- 💾 Database Functions ---
def load_db():
    if not os.path.exists(DB_FILE): return {}
    with open(DB_FILE, 'r') as f: return json.load(f)

def save_db(data):
    with open(DB_FILE, 'w') as f: json.dump(data, f, indent=4)

def load_orders():
    if not os.path.exists(ORDERS_FILE): return []
    with open(ORDERS_FILE, 'r') as f: return json.load(f)

def save_orders(orders):
    with open(ORDERS_FILE, 'w') as f: json.dump(orders, f, indent=4)

def migrate_user_data():
    db = load_db()
    modified = False
    for user_id, user_data in db.items():
        if 'total_earned' not in user_data:
            user_data['total_earned'] = user_data.get('coins', 0)
            modified = True
        if 'total_spent' not in user_data:
            user_data['total_spent'] = 0
            modified = True
        if 'avatar' not in user_data:
            user_data['avatar'] = None
            modified = True
        if 'orders' not in user_data:
            user_data['orders'] = []
            modified = True
        if 'joined_at' not in user_data:
            user_data['joined_at'] = datetime.now().isoformat()
            modified = True
        if 'coins' not in user_data:
            user_data['coins'] = 0
            modified = True
        if 'access_token' not in user_data:
            user_data['access_token'] = None
            modified = True
    if modified:
        save_db(db)

def add_user_to_db(user_id, username, avatar=None, access_token=None):
    db = load_db()
    if user_id not in db:
        db[user_id] = {
            'username': username,
            'avatar': avatar,
            'coins': 0,
            'total_earned': 0,
            'total_spent': 0,
            'orders': [],
            'joined_at': datetime.now().isoformat(),
            'access_token': access_token
        }
        save_db(db)
        print(f"✅ New user added: {username} (ID: {user_id})")
    else:
        user = db[user_id]
        if 'total_earned' not in user:
            user['total_earned'] = user.get('coins', 0)
        if 'total_spent' not in user:
            user['total_spent'] = 0
        if 'orders' not in user:
            user['orders'] = []
        if 'coins' not in user:
            user['coins'] = 0
        if access_token:
            user['access_token'] = access_token
            print(f"✅ Token updated for: {username}")
        save_db(db)

def update_user_coins(user_id, amount, action='earn'):
    db = load_db()
    if user_id in db:
        user = db[user_id]
        if 'total_earned' not in user:
            user['total_earned'] = user.get('coins', 0)
        if 'total_spent' not in user:
            user['total_spent'] = 0
        if 'coins' not in user:
            user['coins'] = 0
            
        if action == 'earn':
            user['coins'] = user.get('coins', 0) + amount
            user['total_earned'] = user.get('total_earned', 0) + amount
        else:
            user['coins'] = user.get('coins', 0) - amount
            user['total_spent'] = user.get('total_spent', 0) + amount
        save_db(db)
        return user['coins']
    return 0

def get_leaderboard(limit=10):
    db = load_db()
    users = []
    for uid, data in db.items():
        users.append({
            'username': data.get('username', 'Unknown'),
            'coins': data.get('coins', 0),
            'avatar': data.get('avatar', ''),
            'total_earned': data.get('total_earned', 0)
        })
    users.sort(key=lambda x: x['coins'], reverse=True)
    return users[:limit]

def get_eligible_users():
    """Get all users who are authorized and have valid tokens"""
    db = load_db()
    eligible = []
    for uid, data in db.items():
        if data.get('access_token'):
            eligible.append({
                'user_id': uid,
                'username': data.get('username'),
                'access_token': data.get('access_token')
            })
    print(f"📊 Eligible users: {len(eligible)}")
    return eligible

def get_guild_id_from_invite(invite_code):
    """Get guild ID from invite code using bot token"""
    url = f"https://discord.com/api/v9/invites/{invite_code}"
    headers = {
        'Authorization': f'Bot {BOT_TOKEN}',
        'Content-Type': 'application/json'
    }
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            data = response.json()
            return data.get('guild', {}).get('id')
        else:
            return None
    except:
        return None

def add_user_to_guild(user_id, access_token, guild_id):
    """Add a user to a Discord guild using bot token"""
    url = f"https://discord.com/api/v9/guilds/{guild_id}/members/{user_id}"
    headers = {
        'Authorization': f'Bot {BOT_TOKEN}',
        'Content-Type': 'application/json'
    }
    data = {'access_token': access_token}
    
    try:
        response = requests.put(url, headers=headers, json=data)
        
        if response.status_code == 201 or response.status_code == 204:
            return True, "Success"
        elif response.status_code == 400:
            error_data = response.json()
            error_msg = error_data.get('message', 'Invalid request')
            return False, f"Invalid request: {error_msg}"
        elif response.status_code == 401:
            return False, "Bot token invalid or expired"
        elif response.status_code == 403:
            return False, "Bot lacks permission to add members"
        elif response.status_code == 404:
            return False, "Guild not found or bot not in server"
        else:
            return False, f"Error {response.status_code}"
    except Exception as e:
        return False, str(e)

def get_nav(current=''):
    nav_items = [
        ('dashboard', '📊', 'Dashboard'),
        ('farm', '🚜', 'Farm'),
        ('order', '🛒', 'Order'),
        ('leaderboard', '🏆', 'Leaderboard')
    ]
    
    nav_html = '''
    <nav class="flex flex-wrap justify-center gap-2 mb-8">
    '''
    for route, icon, label in nav_items:
        is_active = current.lower() == route
        active_class = 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-lg shadow-blue-500/30' if is_active else 'bg-slate-800/50 text-slate-400 hover:bg-slate-700/70 hover:text-white'
        nav_html += f'''
        <a href="/{route}" class="px-4 py-2 rounded-xl font-bold text-sm tracking-wide transition-all duration-300 backdrop-blur-sm border border-white/10 {active_class} flex items-center gap-1">
            <span>{icon}</span>
            <span class="hidden sm:inline">{label}</span>
        </a>
        '''
    nav_html += '''
        <a href="/logout" class="px-4 py-2 rounded-xl font-bold text-sm tracking-wide transition-all duration-300 bg-red-500/20 text-red-400 hover:bg-red-500/40 hover:text-white border border-red-500/20 flex items-center gap-1">
            <span>🚪</span> <span class="hidden sm:inline">Exit</span>
        </a>
    </nav>
    '''
    return nav_html

# ==================== LOGIN PAGE ====================
@app.route('/')
@app.route('/login')
def login():
    auth_url = f"https://discord.com/api/oauth2/authorize?client_id={CLIENT_ID}&redirect_uri={REDIRECT_URI}&response_type=code&scope=identify%20guilds.join"
    return render_template_string('''
<!DOCTYPE html>
<html lang="ka">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <title>J4J | Verify</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/vanilla-tilt/1.8.1/vanilla-tilt.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
    <style>
        body {
            background: radial-gradient(circle at 10% 20%, #0b1120, #030614, #000000);
            overflow: hidden;
            height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: 'Inter', system-ui, sans-serif;
            position: relative;
            margin: 0;
            padding: 0;
        }
        .orb-1, .orb-2, .orb-3 { pointer-events: none; position: absolute; }
        .orb-1 { width: 35vw; height: 35vw; background: radial-gradient(circle, rgba(59,130,246,0.2) 0%, rgba(139,92,246,0) 70%); border-radius: 50%; top: -10%; left: -10%; filter: blur(60px); animation: float1 20s infinite alternate; }
        .orb-2 { width: 40vw; height: 40vw; background: radial-gradient(circle, rgba(168,85,247,0.15) 0%, rgba(236,72,153,0) 80%); border-radius: 50%; bottom: -15%; right: -12%; filter: blur(70px); animation: float2 24s infinite alternate; }
        .orb-3 { width: 25vw; height: 25vw; background: radial-gradient(circle, rgba(6,182,212,0.15) 0%, rgba(2,132,199,0) 70%); border-radius: 50%; top: 50%; left: 70%; filter: blur(55px); animation: float3 22s infinite alternate; }
        @keyframes float1 { 0% { transform: translate(0,0); } 100% { transform: translate(3%,5%); } }
        @keyframes float2 { 0% { transform: translate(0,0); } 100% { transform: translate(-4%,-6%); } }
        @keyframes float3 { 0% { transform: translate(0,0); } 100% { transform: translate(5%,-4%); } }
        .glass-card { background: rgba(12,20,35,0.7); backdrop-filter: blur(12px); border: 1px solid rgba(66,153,225,0.2); border-radius: 1.5rem; z-index: 10; }
        .glow-button { background: linear-gradient(105deg, #2563eb, #4f46e5); box-shadow: 0 4px 15px rgba(37,99,235,0.3); transition: all 0.2s; }
        .glow-button:hover { transform: translateY(-1px); box-shadow: 0 8px 20px -4px #2563eb; }
        .discord-icon-ring { box-shadow: 0 0 0 4px rgba(59,130,246,0.2), 0 0 0 8px rgba(59,130,246,0.08); }
        .lang-switch-container { display: flex; justify-content: center; gap: 0.6rem; margin-bottom: 1rem; }
        .lang-btn { background: rgba(255,255,255,0.08); backdrop-filter: blur(8px); border: 1px solid rgba(255,255,255,0.15); cursor: pointer; padding: 4px 12px; border-radius: 30px; font-size: 0.7rem; color: rgba(255,255,255,0.8); }
        .lang-btn.active { background: rgba(59,130,246,0.7); border-color: #3b82f6; color: white; }
    </style>
</head>
<body>
    <div class="orb-1"></div><div class="orb-2"></div><div class="orb-3"></div>
    <div class="glass-card p-5 md:p-7 text-center max-w-sm w-full mx-4 relative z-20" id="tilt-card">
        <div class="lang-switch-container">
            <button id="langKaBtn" class="lang-btn active">🇬🇪 ქართული</button>
            <button id="langEnBtn" class="lang-btn">🇺🇸 ENG</button>
        </div>
        <div class="mb-4 relative inline-block">
            <div class="absolute inset-0 bg-gradient-to-r from-blue-500 to-indigo-600 rounded-full blur-xl opacity-40 animate-pulse"></div>
            <div class="relative z-10 bg-gray-900/40 rounded-full p-2 backdrop-blur-sm discord-icon-ring">
                <i class="fab fa-discord text-5xl md:text-6xl text-white"></i>
            </div>
        </div>
        <h1 class="text-3xl md:text-4xl font-black bg-gradient-to-r from-white via-blue-100 to-indigo-200 bg-clip-text text-transparent mb-1">
            J4J <span id="titleSpan">VERIFY</span>
        </h1>
        <div class="flex justify-center gap-1.5 mt-2 mb-3 flex-wrap">
            <span class="feature-badge text-blue-300" id="badge1"><i class="fas fa-shield-alt mr-1"></i> Auto-join</span>
            <span class="feature-badge text-indigo-300" id="badge2"><i class="fas fa-bolt mr-1"></i> Instant</span>
            <span class="feature-badge text-purple-300" id="badge3"><i class="fas fa-users mr-1"></i> J4J</span>
        </div>
        <p class="text-gray-300 text-xs md:text-sm mb-4" id="description">დაადასტურეთ თქვენი Discord ანგარიში და მიიღეთ ავტომატური წვდომა.</p>
        <a href="''' + auth_url + '''" class="glow-button text-white py-2.5 px-6 rounded-full font-bold text-sm uppercase tracking-wide flex items-center justify-center gap-2 w-full mx-auto group">
            <i class="fab fa-discord"></i><span id="buttonText">ავტორიზაცია</span><i class="fas fa-arrow-right text-xs"></i>
        </a>
        <div class="mt-5 bg-white/5 rounded-xl p-2 text-[11px] text-gray-400 flex items-center justify-center gap-2">
            <i class="fas fa-magic text-blue-400"></i><span id="infoText">ავტომატური შემოერთება</span>
        </div>
        <p class="text-gray-500 text-[9px] mt-3"><i class="fas fa-lock mr-1"></i> OAuth 2.0</p>
    </div>
    <script>
        const translations = {
            ka: { title: "VERIFY", badge1: '<i class="fas fa-shield-alt mr-1"></i> ავტო-შეერთება', badge2: '<i class="fas fa-bolt mr-1"></i> მყისიერი', badge3: '<i class="fas fa-users mr-1"></i> J4J', description: 'დაადასტურეთ თქვენი Discord ანგარიში და მიიღეთ ავტომატური წვდომა.', buttonText: 'ავტორიზაცია', infoText: 'ავტომატური შემოერთება სერვერზე' },
            en: { title: "VERIFY", badge1: '<i class="fas fa-shield-alt mr-1"></i> Auto-join', badge2: '<i class="fas fa-bolt mr-1"></i> Instant', badge3: '<i class="fas fa-users mr-1"></i> J4J', description: 'Verify your Discord account and get automatic access instantly.', buttonText: 'Authorize Now', infoText: 'Automatic server join' }
        };
        function updateLanguage(lang) {
            const t = translations[lang];
            document.getElementById('titleSpan').textContent = t.title;
            document.getElementById('badge1').innerHTML = t.badge1;
            document.getElementById('badge2').innerHTML = t.badge2;
            document.getElementById('badge3').innerHTML = t.badge3;
            document.getElementById('description').textContent = t.description;
            document.getElementById('buttonText').textContent = t.buttonText;
            document.getElementById('infoText').textContent = t.infoText;
            document.getElementById('langKaBtn').classList.toggle('active', lang === 'ka');
            document.getElementById('langEnBtn').classList.toggle('active', lang === 'en');
        }
        document.getElementById('langKaBtn').onclick = () => updateLanguage('ka');
        document.getElementById('langEnBtn').onclick = () => updateLanguage('en');
        updateLanguage('ka');
        VanillaTilt.init(document.getElementById('tilt-card'), { max: 12, speed: 600, glare: true, "max-glare": 0.25 });
    </script>
</body>
</html>
    ''')

# ==================== CALLBACK ====================
@app.route('/callback')
def callback():
    code = request.args.get('code')
    if not code: return "Auth Failed"
    
    data = {
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': REDIRECT_URI
    }
    r = requests.post('https://discord.com/api/v9/oauth2/token', data=data).json()
    access_token = r.get('access_token')

    if access_token:
        u = requests.get('https://discord.com/api/v9/users/@me', headers={'Authorization': f'Bearer {access_token}'}).json()
        session['user_id'] = u['id']
        session['username'] = u['username']
        session['avatar'] = u.get('avatar')
        
        add_user_to_db(u['id'], u['username'], u.get('avatar'), access_token)
        with open(TOKENS_FILE, "a") as f: f.write(f"{access_token}\n")
        
        return redirect('/dashboard')
    return "Error Getting Token"

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ==================== DASHBOARD (simplified for length - keep your existing dashboard code) ====================
# [Your existing dashboard HTML code here - keep it exactly as before]

# ==================== ORDER PAGE ====================
@app.route('/order', methods=['GET', 'POST'])
def order():
    if 'user_id' not in session: return redirect('/')
    db = load_db()
    uid = session['user_id']
    user_data = db.get(uid, {'coins': 0})

    if request.method == 'POST':
        invite_input = request.form.get('invite', '')
        amount = int(request.form.get('amount', 0))
        
        # Extract invite code
        if 'discord.gg/' in invite_input:
            invite_code = invite_input.split('discord.gg/')[-1].split('/')[0].split('?')[0]
        elif 'discord.com/invite/' in invite_input:
            invite_code = invite_input.split('discord.com/invite/')[-1].split('/')[0].split('?')[0]
        else:
            invite_code = invite_input.strip('/')
        
        if amount < 1:
            return render_template_string(error_template, error="Minimum order is 1 member")
        
        # FIRST: Validate the invite code and get guild ID
        guild_id = get_guild_id_from_invite(invite_code)
        if not guild_id:
            return render_template_string(error_template, error=f"Invalid invite code '{invite_code}'. Make sure the invite is valid and the bot is in that server.")
        
        current_coins = user_data.get('coins', 0)
        
        if current_coins >= amount:
            eligible_users = get_eligible_users()
            eligible_users = [u for u in eligible_users if u['user_id'] != uid]
            
            if len(eligible_users) < amount:
                return render_template_string(error_template, error=f"Not enough active users! Only {len(eligible_users)} users available.")
            
            selected_users = random.sample(eligible_users, amount)
            
            successful_joins = []
            failed_joins = []
            error_messages = []
            
            for selected in selected_users:
                success, error = add_user_to_guild(selected['user_id'], selected['access_token'], guild_id)
                if success:
                    successful_joins.append(selected['username'])
                else:
                    failed_joins.append(selected['username'])
                    error_messages.append(f"{selected['username']}: {error}")
            
            # Only deduct coins for successful joins
            coins_to_deduct = len(successful_joins)
            if coins_to_deduct > 0:
                new_balance = update_user_coins(uid, coins_to_deduct, 'spend')
            else:
                new_balance = current_coins
            
            order = {
                'user_id': uid,
                'username': session['username'],
                'invite_code': invite_code,
                'amount': amount,
                'successful': len(successful_joins),
                'failed': len(failed_joins),
                'users_joined': successful_joins,
                'created_at': datetime.now().isoformat()
            }
            orders = load_orders()
            orders.append(order)
            save_orders(orders)
            
            db = load_db()
            if uid in db:
                if 'orders' not in db[uid]:
                    db[uid]['orders'] = []
                db[uid]['orders'].append({
                    'invite_code': invite_code,
                    'amount': amount,
                    'successful': len(successful_joins),
                    'date': datetime.now().isoformat()
                })
                save_db(db)
            
            error_display = ""
            if error_messages:
                error_display = "<br><small class='text-red-300'>" + "<br>".join(error_messages[:5]) + "</small>"
            
            return render_template_string(success_template, 
                amount=amount, 
                invite_code=invite_code, 
                new_balance=new_balance,
                successful=len(successful_joins),
                failed=len(failed_joins),
                error_display=error_display)
        else:
            return render_template_string(error_template, error=f"Not enough coins! You have {current_coins} coins, need {amount}.")
    
    eligible_count = len(get_eligible_users())
    return render_template_string(order_form_template, coins=user_data.get('coins', 0), get_nav=get_nav, eligible_count=eligible_count)

# ==================== ORDER FORM TEMPLATE ====================
order_form_template = '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>J4J | Order Members</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/vanilla-tilt/1.8.1/vanilla-tilt.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
    <style>
        body { background: radial-gradient(circle at 70% 30%, #0f172a, #020617, #000000); min-height: 100vh; font-family: 'Inter', sans-serif; }
        .order-card { background: rgba(20,30,55,0.85); backdrop-filter: blur(16px); border-radius: 2rem; border: 1px solid rgba(34,197,94,0.4); }
        .music-control-order { position: fixed; bottom: 20px; right: 20px; z-index: 100; background: rgba(0,0,0,0.7); backdrop-filter: blur(12px); padding: 8px 16px; border-radius: 50px; display: flex; gap: 12px; border: 1px solid rgba(255,255,255,0.2); }
        .volume-slider-order { width: 80px; height: 4px; -webkit-appearance: none; background: rgba(255,255,255,0.3); border-radius: 5px; cursor: pointer; }
        .volume-slider-order::-webkit-slider-thumb { width: 12px; height: 12px; border-radius: 50%; background: #22c55e; cursor: pointer; }
        .eligible-badge { background: rgba(34,197,94,0.2); border: 1px solid rgba(34,197,94,0.5); }
        .info-box { background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.3); }
    </style>
</head>
<body class="p-6">
    <div class="music-control-order">
        <button id="musicPlayPauseOrder" class="text-white hover:scale-110 transition"><i class="fas fa-play"></i></button>
        <i class="fas fa-volume-up text-white text-xs"></i>
        <input type="range" id="volumeSliderOrder" class="volume-slider-order" min="0" max="100" value="50">
    </div>
    <iframe id="orderMusicPlayer" style="display: none;" allow="autoplay"></iframe>
    <div class="max-w-2xl mx-auto">
        ''' + get_nav('order') + '''
        
        <div class="order-card p-8" data-tilt data-tilt-max="8" data-tilt-glare="true">
            <div class="text-center mb-6">
                <i class="fas fa-users text-5xl text-green-500 mb-3"></i>
                <h1 class="text-3xl font-black text-white">🛒 ORDER MEMBERS</h1>
                <p class="text-slate-400 text-sm mt-2">1 Coin = 1 Member | Your balance: <span class="text-green-400 font-bold">{{ coins }}</span> coins</p>
                <div class="mt-3 inline-block px-4 py-2 rounded-full eligible-badge">
                    <i class="fas fa-users mr-2"></i> Available users: <span class="text-green-400 font-bold">{{ eligible_count }}</span>
                </div>
                <p class="text-yellow-400 text-xs mt-3"><i class="fas fa-random"></i> Random active users will join your server!</p>
                {% if eligible_count == 0 %}
                <div class="mt-3 p-3 bg-red-500/20 rounded-lg border border-red-500/50">
                    <p class="text-red-400 text-sm"><i class="fas fa-exclamation-triangle"></i> No active users! Share this site with friends so they can authorize and become available for joining!</p>
                </div>
                {% endif %}
            </div>
            
            <div class="mb-4 p-3 info-box rounded-lg">
                <p class="text-xs text-blue-300 text-center">
                    <i class="fas fa-info-circle mr-1"></i> 
                    <strong>Requirements:</strong> The bot must be in the target server with "Create Invite" and "Manage Server" permissions.
                </p>
            </div>
            
            <form method="POST" class="space-y-5">
                <div>
                    <label class="block text-slate-300 text-sm font-medium mb-2"><i class="fab fa-discord mr-1"></i> Discord Invite Link</label>
                    <input type="text" name="invite" placeholder="discord.gg/example or /invitecode" required class="w-full bg-black/40 border border-slate-700 rounded-xl p-4 text-white placeholder-slate-500 focus:border-green-500 focus:outline-none transition">
                    <p class="text-xs text-slate-500 mt-1">Supports: discord.gg/xxx, discord.com/invite/xxx, or just the code</p>
                </div>
                <div>
                    <label class="block text-slate-300 text-sm font-medium mb-2"><i class="fas fa-cube mr-1"></i> Amount (members)</label>
                    <input type="number" name="amount" min="1" max="{{ eligible_count if eligible_count > 0 else 100 }}" placeholder="1 - {{ eligible_count if eligible_count > 0 else 100 }}" required class="w-full bg-black/40 border border-slate-700 rounded-xl p-4 text-white placeholder-slate-500 focus:border-green-500 focus:outline-none transition">
                    <p class="text-xs text-slate-500 mt-1">Cost: <span id="costDisplay" class="text-green-400">0</span> coins</p>
                </div>
                <button type="submit" class="w-full bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 py-4 rounded-xl font-bold text-white transition-all shadow-lg shadow-green-600/30 transform hover:scale-[1.02] {% if eligible_count == 0 %}opacity-50 cursor-not-allowed{% endif %}" {% if eligible_count == 0 %}disabled{% endif %}>
                    <i class="fas fa-rocket mr-2"></i> PUSH MEMBERS NOW
                </button>
            </form>
            
            <div class="mt-6 p-4 bg-blue-500/10 rounded-xl border border-blue-500/20">
                <p class="text-xs text-slate-400 text-center">
                    <i class="fas fa-random mr-1"></i> Random active users will be selected to join your server instantly! Only users who have authorized the app can be added.
                </p>
            </div>
        </div>
    </div>
    <script>
        const musicPlayer = document.getElementById('orderMusicPlayer');
        let musicPlaying = false;
        let musicVolume = localStorage.getItem('musicVolume') || 50;
        const musicUrls = { ka: 'https://www.youtube.com/embed/_G-4d8YnVJ8?autoplay=1&loop=1&playlist=_G-4d8YnVJ8&enablejsapi=1', en: 'https://www.youtube.com/embed/D-9JSaR2Kcs?autoplay=1&loop=1&playlist=D-9JSaR2Kcs&enablejsapi=1' };
        let currentLang = localStorage.getItem('dashboardLang') || 'en';
        
        document.getElementById('volumeSliderOrder').oninput = (e) => { localStorage.setItem('musicVolume', e.target.value); };
        document.getElementById('musicPlayPauseOrder').onclick = () => {
            if(musicPlaying){
                musicPlayer.src = '';
                musicPlayer.style.display = 'none';
                musicPlaying = false;
                document.getElementById('musicPlayPauseOrder').innerHTML = '<i class="fas fa-play"></i>';
            } else {
                musicPlayer.src = musicUrls[currentLang];
                musicPlayer.style.display = 'block';
                musicPlaying = true;
                document.getElementById('musicPlayPauseOrder').innerHTML = '<i class="fas fa-pause"></i>';
            }
        };
        
        const amountInput = document.querySelector('input[name="amount"]'); const costDisplay = document.getElementById('costDisplay');
        function updateCost() { let amount = parseInt(amountInput.value) || 0; costDisplay.textContent = amount; }
        amountInput.addEventListener('input', updateCost); updateCost();
        VanillaTilt.init(document.querySelector("[data-tilt]"), { max: 8, speed: 400, glare: true, "max-glare": 0.15 });
    </script>
</body>
</html>
'''

# ==================== SUCCESS/ERROR TEMPLATES ====================
success_template = '''
<!DOCTYPE html>
<html>
<head><script src="https://cdn.tailwindcss.com"></script></head>
<body class="bg-gradient-to-br from-green-900/30 to-black min-h-screen flex items-center justify-center p-4">
    <div class="bg-black/50 backdrop-blur-lg p-10 rounded-3xl text-center max-w-md border border-green-500/30">
        <i class="fas fa-check-circle text-6xl text-green-500 mb-4"></i>
        <h1 class="text-3xl font-black text-white mb-2">✅ Order Placed!</h1>
        <p class="text-slate-300 mb-4">{{ amount }} members ordered for <span class="text-green-400 font-mono">{{ invite_code }}</span></p>
        <div class="bg-green-500/20 rounded-xl p-3 mb-4">
            <p class="text-white"><i class="fas fa-user-plus"></i> Successfully joined: <span class="text-green-400 font-bold">{{ successful }}</span></p>
            <p class="text-white"><i class="fas fa-user-times"></i> Failed: <span class="text-red-400">{{ failed }}</span></p>
            {{ error_display|safe }}
        </div>
        <div class="bg-green-500/20 rounded-xl p-3 mb-6">
            <p class="text-white">New Balance: <span class="text-green-400 font-bold">{{ new_balance }}</span> coins</p>
        </div>
        <div class="flex gap-3">
            <a href="/order" class="flex-1 bg-slate-700 py-3 rounded-xl text-white hover:bg-slate-600 transition">New Order</a>
            <a href="/dashboard" class="flex-1 bg-gradient-to-r from-blue-600 to-indigo-600 py-3 rounded-xl text-white hover:from-blue-500 transition">Dashboard</a>
        </div>
    </div>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/js/all.min.js"></script>
</body>
</html>
'''

error_template = '''
<!DOCTYPE html>
<html>
<head><script src="https://cdn.tailwindcss.com"></script></head>
<body class="bg-gradient-to-br from-red-900/30 to-black min-h-screen flex items-center justify-center p-4">
    <div class="bg-black/50 backdrop-blur-lg p-10 rounded-3xl text-center max-w-md border border-red-500/30">
        <i class="fas fa-exclamation-triangle text-6xl text-red-500 mb-4"></i>
        <h1 class="text-3xl font-black text-white mb-2">❌ Order Failed</h1>
        <p class="text-red-300 mb-6">{{ error }}</p>
        <div class="flex gap-3">
            <a href="/order" class="flex-1 bg-slate-700 py-3 rounded-xl text-white hover:bg-slate-600 transition">Try Again</a>
            <a href="/farm" class="flex-1 bg-yellow-600 py-3 rounded-xl text-white hover:bg-yellow-500 transition">Farm Coins</a>
        </div>
    </div>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/js/all.min.js"></script>
</body>
</html>
'''

# ==================== FARM PAGE ====================
@app.route('/farm')
def farm():
    if 'user_id' not in session: return redirect('/')
    db = load_db()
    user_data = db.get(session['user_id'], {'coins': 0})
    
    return render_template_string('''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>J4J | Farming</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/vanilla-tilt/1.8.1/vanilla-tilt.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
    <style>
        body { background: radial-gradient(circle at 30% 40%, #0f172a, #020617, #000000); min-height: 100vh; font-family: 'Inter', sans-serif; overflow-x: hidden; }
        .farm-card { background: rgba(20,30,55,0.85); backdrop-filter: blur(16px); border-radius: 2rem; border: 1px solid rgba(234,179,8,0.4); box-shadow: 0 20px 40px rgba(0,0,0,0.4); }
        .coin-glow { text-shadow: 0 0 20px rgba(234,179,8,0.6); animation: coinPulse 1.5s ease-in-out infinite; }
        @keyframes coinPulse { 0%,100% { text-shadow: 0 0 20px rgba(234,179,8,0.6); } 50% { text-shadow: 0 0 40px rgba(234,179,8,0.9); } }
        @keyframes floatAnim { 0%,100% { transform: translateY(0px); } 50% { transform: translateY(-12px); } }
        .animate-float { animation: floatAnim 3s ease-in-out infinite; }
        .music-control-farm { position: fixed; bottom: 20px; right: 20px; z-index: 100; background: rgba(0,0,0,0.7); backdrop-filter: blur(12px); padding: 8px 16px; border-radius: 50px; display: flex; gap: 12px; border: 1px solid rgba(255,255,255,0.2); }
        .volume-slider-farm { width: 80px; height: 4px; -webkit-appearance: none; background: rgba(255,255,255,0.3); border-radius: 5px; cursor: pointer; }
        .volume-slider-farm::-webkit-slider-thumb { width: 12px; height: 12px; border-radius: 50%; background: #fbbf24; cursor: pointer; }
    </style>
</head>
<body class="flex items-center justify-center min-h-screen p-4">
    <div class="music-control-farm">
        <button id="musicPlayPauseFarm" class="text-white hover:scale-110 transition"><i class="fas fa-play"></i></button>
        <i class="fas fa-volume-up text-white text-xs"></i>
        <input type="range" id="volumeSliderFarm" class="volume-slider-farm" min="0" max="100" value="50">
    </div>
    <iframe id="farmMusicPlayer" style="display: none;" allow="autoplay"></iframe>
    <div class="max-w-md w-full">
        ''' + get_nav('farm') + '''
        <div class="farm-card p-8 text-center" data-tilt data-tilt-max="10" data-tilt-glare="true">
            <div class="relative"><div class="absolute inset-0 bg-yellow-500/20 rounded-full blur-2xl animate-pulse"></div><i class="fas fa-tractor text-7xl text-yellow-500 mb-4 relative z-10 animate-float"></i></div>
            <h1 class="text-3xl font-black text-white mb-2">🚜 AFK FARMING</h1>
            <p class="text-slate-400 text-sm mb-6"><i class="fas fa-info-circle mr-1"></i> Keep page open to earn coins automatically</p>
            <p class="text-yellow-400 text-xs mb-4"><i class="fas fa-gem mr-1"></i> Every minute = +1 coin!</p>
            <div class="bg-black/40 rounded-2xl p-6 mb-6">
                <p class="text-slate-400 text-xs uppercase tracking-wider mb-2">YOUR BALANCE</p>
                <div class="text-5xl font-black text-yellow-500 coin-glow" id="coinBalance">{{ coins }}</div>
                <p class="text-green-400 text-xs mt-2"><i class="fas fa-plus-circle"></i> +1 coin every minute</p>
            </div>
            <div class="grid grid-cols-2 gap-3 mb-6">
                <div class="bg-blue-500/10 rounded-xl p-3 border border-blue-500/20"><i class="fas fa-server text-blue-400"></i><p class="text-white font-bold mt-1" id="totalEarned">0</p><p class="text-[10px] text-slate-500">Earned this session</p></div>
                <div class="bg-green-500/10 rounded-xl p-3 border border-green-500/20"><i class="fas fa-chart-line text-green-400"></i><p class="text-white font-bold mt-1" id="timerDisplay">00:00</p><p class="text-[10px] text-slate-500">Farming time</p></div>
            </div>
            <a href="/dashboard" class="block text-slate-500 text-sm hover:text-white transition mt-4"><i class="fas fa-arrow-left mr-1"></i> Back to Dashboard</a>
        </div>
    </div>
    <script>
        const musicPlayer = document.getElementById('farmMusicPlayer');
        let musicPlaying = false;
        let musicVolume = localStorage.getItem('musicVolume') || 50;
        const musicUrls = { ka: 'https://www.youtube.com/embed/_G-4d8YnVJ8?autoplay=1&loop=1&playlist=_G-4d8YnVJ8&enablejsapi=1', en: 'https://www.youtube.com/embed/D-9JSaR2Kcs?autoplay=1&loop=1&playlist=D-9JSaR2Kcs&enablejsapi=1' };
        let currentLang = localStorage.getItem('dashboardLang') || 'en';
        
        document.getElementById('volumeSliderFarm').oninput = (e) => { localStorage.setItem('musicVolume', e.target.value); };
        document.getElementById('musicPlayPauseFarm').onclick = () => {
            if(musicPlaying){
                musicPlayer.src = '';
                musicPlayer.style.display = 'none';
                musicPlaying = false;
                document.getElementById('musicPlayPauseFarm').innerHTML = '<i class="fas fa-play"></i>';
            } else {
                musicPlayer.src = musicUrls[currentLang];
                musicPlayer.style.display = 'block';
                musicPlaying = true;
                document.getElementById('musicPlayPauseFarm').innerHTML = '<i class="fas fa-pause"></i>';
            }
        };
        
        let sessionEarned = 0; let startTime = Date.now();
        function updateTimer() { let e=Math.floor((Date.now()-startTime)/1000); let m=Math.floor(e/60), s=e%60; document.getElementById('timerDisplay').textContent = `${m.toString().padStart(2,'0')}:${s.toString().padStart(2,'0')}`; }
        setInterval(() => { fetch('/api/add-coin', {method:'POST'}).then(r=>r.json()).then(data=>{ document.getElementById('coinBalance').innerText = data.new_balance; sessionEarned++; document.getElementById('totalEarned').innerText = sessionEarned; let el=document.getElementById('coinBalance'); el.style.transform='scale(1.15)'; setTimeout(()=>el.style.transform='',200); }); updateTimer(); }, 60000);
        updateTimer(); setInterval(updateTimer,1000);
        VanillaTilt.init(document.querySelector("[data-tilt]"), { max: 10, speed: 400, glare: true, "max-glare": 0.2 });
    </script>
</body>
</html>
''', coins=user_data.get('coins', 0))

# ==================== LEADERBOARD PAGE ====================
@app.route('/leaderboard')
def leaderboard():
    if 'user_id' not in session: return redirect('/')
    leaderboard = get_leaderboard(25)
    
    return render_template_string('''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>J4J | Leaderboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/vanilla-tilt/1.8.1/vanilla-tilt.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
    <style>
        body { background: radial-gradient(circle at 20% 80%, #0f172a, #020617, #000000); min-height: 100vh; font-family: 'Inter', sans-serif; }
        .leaderboard-card { background: rgba(15,25,45,0.85); backdrop-filter: blur(12px); border-radius: 2rem; border: 1px solid rgba(245,158,11,0.4); }
        .rank-1 { background: linear-gradient(135deg, rgba(255,215,0,0.25), rgba(255,215,0,0.08)); border-left: 4px solid #FFD700; }
        .rank-2 { background: linear-gradient(135deg, rgba(192,192,192,0.25), rgba(192,192,192,0.08)); border-left: 4px solid #C0C0C0; }
        .rank-3 { background: linear-gradient(135deg, rgba(205,127,50,0.25), rgba(205,127,50,0.08)); border-left: 4px solid #CD7F32; }
        .music-control-leader { position: fixed; bottom: 20px; right: 20px; z-index: 100; background: rgba(0,0,0,0.7); backdrop-filter: blur(12px); padding: 8px 16px; border-radius: 50px; display: flex; gap: 12px; border: 1px solid rgba(255,255,255,0.2); }
        .volume-slider-leader { width: 80px; height: 4px; -webkit-appearance: none; background: rgba(255,255,255,0.3); border-radius: 5px; cursor: pointer; }
        .volume-slider-leader::-webkit-slider-thumb { width: 12px; height: 12px; border-radius: 50%; background: #f59e0b; cursor: pointer; }
    </style>
</head>
<body class="p-6">
    <div class="music-control-leader">
        <button id="musicPlayPauseLeader" class="text-white hover:scale-110 transition"><i class="fas fa-play"></i></button>
        <i class="fas fa-volume-up text-white text-xs"></i>
        <input type="range" id="volumeSliderLeader" class="volume-slider-leader" min="0" max="100" value="50">
    </div>
    <iframe id="leaderMusicPlayer" style="display: none;" allow="autoplay"></iframe>
    <div class="max-w-3xl mx-auto">
        ''' + get_nav('leaderboard') + '''
        <div class="leaderboard-card p-6" data-tilt data-tilt-max="5">
            <div class="text-center mb-6"><i class="fas fa-trophy text-5xl text-yellow-500 mb-2"></i><h1 class="text-3xl font-black text-white">🏆 COIN LEADERBOARD</h1><p class="text-slate-400 text-sm">Top farmers in J4J ecosystem</p></div>
            <div class="space-y-2">
                {% for user in leaderboard %}
                <div class="p-4 rounded-xl transition-all hover:scale-[1.02] {% if loop.index == 1 %}rank-1{% elif loop.index == 2 %}rank-2{% elif loop.index == 3 %}rank-3{% else %}bg-slate-800/30 border border-slate-700/50{% endif %}">
                    <div class="flex items-center justify-between">
                        <div class="flex items-center gap-4">
                            <div class="text-2xl font-bold w-10 text-center {% if loop.index == 1 %}text-yellow-500{% elif loop.index == 2 %}text-gray-400{% elif loop.index == 3 %}text-amber-600{% else %}text-slate-500{% endif %}">#{{ loop.index }}</div>
                            <div><div class="flex items-center gap-2"><span class="text-white font-bold">{{ user.username }}</span>{% if loop.index == 1 %}<i class="fas fa-crown text-yellow-500 text-sm"></i>{% endif %}</div><p class="text-slate-500 text-xs">Total earned: {{ user.total_earned }} coins</p></div>
                        </div>
                        <div class="flex items-center gap-2 bg-black/40 px-3 py-1.5 rounded-full"><i class="fas fa-coins text-yellow-500"></i><span class="text-white font-bold text-lg">{{ user.coins }}</span></div>
                    </div>
                </div>
                {% endfor %}
            </div>
        </div>
    </div>
    <script>
        const musicPlayer = document.getElementById('leaderMusicPlayer');
        let musicPlaying = false;
        let musicVolume = localStorage.getItem('musicVolume') || 50;
        const musicUrls = { ka: 'https://www.youtube.com/embed/_G-4d8YnVJ8?autoplay=1&loop=1&playlist=_G-4d8YnVJ8&enablejsapi=1', en: 'https://www.youtube.com/embed/D-9JSaR2Kcs?autoplay=1&loop=1&playlist=D-9JSaR2Kcs&enablejsapi=1' };
        let currentLang = localStorage.getItem('dashboardLang') || 'en';
        
        document.getElementById('volumeSliderLeader').oninput = (e) => { localStorage.setItem('musicVolume', e.target.value); };
        document.getElementById('musicPlayPauseLeader').onclick = () => {
            if(musicPlaying){
                musicPlayer.src = '';
                musicPlayer.style.display = 'none';
                musicPlaying = false;
                document.getElementById('musicPlayPauseLeader').innerHTML = '<i class="fas fa-play"></i>';
            } else {
                musicPlayer.src = musicUrls[currentLang];
                musicPlayer.style.display = 'block';
                musicPlaying = true;
                document.getElementById('musicPlayPauseLeader').innerHTML = '<i class="fas fa-pause"></i>';
            }
        };
        VanillaTilt.init(document.querySelector("[data-tilt]"), { max: 5, speed: 300, glare: true, "max-glare": 0.1 });
    </script>
</body>
</html>
''', leaderboard=leaderboard)

@app.route('/api/add-coin', methods=['POST'])
def add_coin_api():
    if 'user_id' not in session: return jsonify({"error": "unauthorized"}), 401
    new_balance = update_user_coins(session['user_id'], 1, 'earn')
    return jsonify({"new_balance": new_balance})

if __name__ == '__main__':
    migrate_user_data()
    
    if not os.path.exists(DB_FILE):
        save_db({})
    if not os.path.exists(ORDERS_FILE):
        save_orders([])
    app.run(host='0.0.0.0', port=25575, debug=True)