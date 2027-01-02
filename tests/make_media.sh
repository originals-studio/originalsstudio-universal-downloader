#!/bin/bash
# Test clips shaped like YouTube's: separate picture and sound, 4K only in VP9, 1080p in H.264.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
D="$1"; mkdir -p "$D"; cd "$D"
V="-f lavfi -i testsrc2=s=3840x2160:r=30000/1001:d=12"
A="-f lavfi -i sine=440:r=48000:d=12"
q="-v error -y"
[ -f v2160.webm ] || ffmpeg $q $V -c:v libvpx-vp9 -deadline realtime -cpu-used 8 -b:v 8M -g 90 v2160.webm
[ -f v1080.mp4 ] || ffmpeg $q $V -vf scale=1920:1080 -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 90 v1080.mp4
[ -f v720.mp4 ] || ffmpeg $q $V -vf scale=1280:720 -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 90 v720.mp4
[ -f a.webm ] || ffmpeg $q $A -ac 2 -c:a libopus -b:a 160k a.webm
[ -f a.m4a ] || ffmpeg $q $A -ac 2 -c:a aac -b:a 128k a.m4a
[ -f thumb.jpg ] || ffmpeg $q $V -frames:v 1 -vf scale=1280:720 thumb.jpg
mkdir -p dash hls
[ -f dash/x.mpd ] || ffmpeg $q -i v720.mp4 -i a.m4a -map 0 -map 1 -c copy -seg_duration 3 -f dash dash/x.mpd
[ -f hls/x.m3u8 ] || ffmpeg $q -i v720.mp4 -i a.m4a -map 0 -map 1 -c copy -hls_time 3 -hls_playlist_type vod hls/x.m3u8
[ -f true.flac ] || ffmpeg $q $A -ac 2 -c:a flac true.flac
[ -f big.wav ] || ffmpeg $q -f lavfi -i anoisesrc=r=96000:d=75:seed=7 -ac 2 -c:a pcm_s24le big.wav
[ -f reel.webm ] || ffmpeg $q -f lavfi -i "testsrc2=s=2560x1440:r=30:d=4,noise=alls=60:allf=t" -c:v libvpx-vp9 -deadline realtime -cpu-used 8 -row-mt 1 -b:v 60M -g 30 reel.webm
[ -f talk200.webm ] || ffmpeg $q -f lavfi -i "aevalsrc='0.3*sin(2*PI*(200+40*sin(2*PI*0.2*t))*t)+0.2*sin(2*PI*1500*t)*sin(2*PI*3*t)|0.3*sin(2*PI*330*t)':s=48000:d=200" -c:a libopus -b:a 160k talk200.webm
# files as cameras, phones and editors leave them, for the converter
mkdir -p conv/card/B
T="-f lavfi -i testsrc2=s=1920x1080:r=25:d=6"
[ -f conv/cam.mov ] || ffmpeg $q $T -f lavfi -i sine=440:r=48000:d=6 -f lavfi -i sine=880:r=48000:d=6 -map 0 -map 1 -map 2 -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 25 -c:a pcm_s16le -timecode 10:00:00:00 -metadata title="Take 1" conv/cam.mov
[ -f conv/cam2.mov ] || ffmpeg $q -f lavfi -i testsrc=s=1920x1080:r=25:d=4 -f lavfi -i sine=600:r=48000:d=4 -f lavfi -i sine=900:r=48000:d=4 -map 0 -map 1 -map 2 -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 25 -c:a pcm_s16le conv/cam2.mov
[ -f conv/clip.mp4 ] || ffmpeg $q $T -f lavfi -i "sine=440:r=48000:d=6,volume=0.1" -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 250 -c:a aac -b:a 128k conv/clip.mp4
[ -f conv/phone.mp4 ] || { ffmpeg $q -f lavfi -i testsrc2=s=1280x720:r=30000/1001:d=4 -f lavfi -i sine=440:r=44100:d=4 -c:v libx264 -preset veryfast -pix_fmt yuv420p -c:a aac conv/lying.mp4
  ffmpeg $q -display_rotation 90 -i conv/lying.mp4 -c copy conv/phone.mp4 && rm conv/lying.mp4; }
[ -f conv/hdr.mov ] || ffmpeg $q -f lavfi -i testsrc2=s=1280x720:r=24:d=2 -c:v libx265 -preset ultrafast -x265-params log-level=error -pix_fmt yuv420p10le -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc -tag:v hvc1 conv/hdr.mov
[ -f conv/alpha.mov ] || ffmpeg $q -f lavfi -i "color=red@0.0:s=640x360:r=25:d=2,format=rgba,drawbox=x=100:y=80:w=200:h=150:color=lime@1:t=fill:replace=1" -c:v prores_ks -profile:v 4 -pix_fmt yuva444p10le conv/alpha.mov
[ -f conv/logo.png ] || ffmpeg $q -f lavfi -i "color=red@0.0:s=600x400,format=rgba,drawbox=x=100:y=80:w=200:h=150:color=lime@1:t=fill:replace=1" -frames:v 1 conv/logo.png
[ -f conv/photo.jpg ] || ffmpeg $q -f lavfi -i testsrc2=s=2400x1600 -frames:v 1 conv/photo.jpg
[ -f conv/song.mp3 ] || ffmpeg $q -f lavfi -i "sine=330:r=44100:d=8,volume=0.2" -i conv/photo.jpg -map 0 -map 1 -c:a libmp3lame -b:a 192k -vf scale=500:-1 -c:v mjpeg -disposition:v attached_pic -metadata title="เพลงทดสอบ" -metadata artist="Tester" conv/song.mp3
[ -f conv/deep.wav ] || ffmpeg $q -f lavfi -i sine=330:r=96000:d=5 -ac 2 -c:a pcm_s24le conv/deep.wav
[ -f conv/quiet.mp4 ] || ffmpeg $q -f lavfi -i testsrc2=s=640x360:r=25:d=3 -c:v libx264 -preset veryfast -pix_fmt yuv420p conv/quiet.mp4
[ -f conv/broken.mp4 ] || head -c 60000 conv/clip.mp4 | tail -c 50000 > conv/broken.mp4
[ -f conv/card/A002.mp4 ] || { cp conv/quiet.mp4 conv/card/A002.mp4; cp conv/quiet.mp4 conv/card/A10.mp4; cp conv/quiet.mp4 conv/card/B/C1.mp4; echo note > conv/card/read.txt; }
: "${PY:=python3}"
[ -f beat.wav ] || "$PY" "$HERE/make_beat.py" beat.wav
[ -f beat.webm ] || ffmpeg $q -i beat.wav -ac 2 -c:a libopus -b:a 128k beat.webm
[ -f beat.m4a ] || ffmpeg $q -i beat.wav -ac 2 -c:a aac -b:a 128k beat.m4a
cat > subs.json3 <<'J'
{"events":[{"tStartMs":0,"dDurationMs":12000},{"tStartMs":1000,"dDurationMs":4000,"segs":[{"utf8":"สวัสดี"},{"utf8":"ครับ"}]},{"tStartMs":3000,"dDurationMs":2000,"segs":[{"utf8":"\n"}]},{"tStartMs":4000,"dDurationMs":3000,"segs":[{"utf8":"บรรทัดสอง"}]}]}
J
[ -f plain.mp4 ] || ffmpeg $q -i v720.mp4 -i a.m4a -map 0:v -map 1:a -c copy -shortest plain.mp4
# six shots, 2 s each but for the last, in 50 pictures a second, and the light copy of it that shows only 25
if [ ! -f cuts50.mp4 ]; then
  n=(97 120 61 143 88 91); i=0; in=(); f=""
  for look in testsrc2 smptehdbars testsrc yuvtestsrc rgbtestsrc "mandelbrot=maxiter=60"; do
    case $look in *=*) in+=(-f lavfi -i "$look:s=1280x720:r=50");; *) in+=(-f lavfi -i "$look=s=1280x720:r=50");; esac
    f+="[$i:v]trim=end_frame=${n[$i]},setsar=1,format=yuv420p[v$i];"; i=$((i + 1))
  done
  ffmpeg $q "${in[@]}" -filter_complex "$f[v0][v1][v2][v3][v4][v5]concat=n=6:v=1[v]" -map "[v]" -r 50 -c:v libx264 -preset veryfast -crf 16 -g 250 cuts50.mp4
  ffmpeg $q -i cuts50.mp4 -vf fps=25,scale=256:144 -c:v libx264 -preset veryfast -g 125 cuts25.mp4
fi
