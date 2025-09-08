from flask import Flask, render_template_string, request, send_file, jsonify
import yt_dlp
import os
import uuid
import threading

app = Flask(__name__)

# Store download progress
download_progress = {}

# (HTML_PAGE remains the same, not changed)

@app.route('/')
def index():
    return render_template_string(HTML_PAGE)

@app.route('/download', methods=['POST'])
def download():
    try:
        data = request.get_json()
        url = data['url']
        format_type = data['format']
        download_id = data['download_id']
        
        # Create downloads directory if it doesn't exist
        os.makedirs("downloads", exist_ok=True)
        
        # Initialize progress
        download_progress[download_id] = {
            'progress': 0,
            'status': 'Starting download...',
            'completed': False
        }

        # 👇 Check if cookies.txt exists
        cookie_file = "cookies.txt" if os.path.exists("cookies.txt") else None
        
        # Set up yt-dlp options based on format
        if format_type == 'mp3':
            filename = f"{download_id}.mp3"
            output_path = f"downloads/{filename}"
            
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': output_path.replace('.mp3', '.%(ext)s'),
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'progress_hooks': [lambda d: progress_hook(d, download_id)],
                'quiet': True,
            }
        else:
            filename = f"{download_id}.mp4"
            output_path = f"downloads/{filename}"
            
            ydl_opts = {
                'format': 'best[height<=720][ext=mp4]',  # Limit to 720p for faster processing
                'outtmpl': output_path,
                'progress_hooks': [lambda d: progress_hook(d, download_id)],
                'merge_output_format': 'mp4',
                'quiet': True,
            }

        # 👇 Add cookie support if file is present
        if cookie_file:
            ydl_opts['cookiefile'] = cookie_file

        # Download in a thread to avoid blocking
        def download_thread():
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                download_progress[download_id]['completed'] = True
                download_progress[download_id]['status'] = 'Download completed!'
            except Exception as e:
                download_progress[download_id]['error'] = str(e)
                download_progress[download_id]['completed'] = True

        thread = threading.Thread(target=download_thread)
        thread.start()
        
        return jsonify({
            'success': True,
            'download_id': download_id
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/progress/<download_id>')
def progress(download_id):
    if download_id in download_progress:
        return jsonify(download_progress[download_id])
    return jsonify({'error': 'Download ID not found'})

@app.route('/download_file/<download_id>')
def download_file(download_id):
    try:
        # Try to find the file with any extension
        for ext in ['.mp4', '.mp3', '.webm', '.m4a']:
            filename = f"{download_id}{ext}"
            filepath = os.path.join("downloads", filename)
            if os.path.exists(filepath):
                # Determine the correct download filename
                if ext in ['.mp3', '.m4a']:
                    download_filename = f"quicksave_audio_{download_id}.mp3"
                else:
                    download_filename = f"quicksave_video_{download_id}.mp4"
                    
                return send_file(filepath, as_attachment=True, download_name=download_filename)
        
        return "File not found", 404
    except Exception as e:
        return str(e), 500

def progress_hook(d, download_id):
    if d['status'] == 'downloading':
        if '_percent_str' in d:
            percent_str = d['_percent_str'].strip().rstrip('%')
            try:
                percent = float(percent_str)
                download_progress[download_id]['progress'] = percent
                download_progress[download_id]['status'] = f'Downloading... {percent:.1f}%'
            except:
                pass
    elif d['status'] == 'finished':
        download_progress[download_id]['progress'] = 100
        download_progress[download_id]['status'] = 'Processing...'

if __name__ == '__main__':
    os.makedirs("downloads", exist_ok=True)
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
