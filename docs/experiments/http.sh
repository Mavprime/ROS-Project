source tools/go2-env.bash
python3 -u tools/interact.py --dry-run >docs/experiments/http2.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..12}; do curl -sf http://localhost:8765/ | grep -q 'Local controls' && break; sleep 1; done
python3 - <<'PY'
import wave,requests,cv2,time
u='http://localhost:8765'
headers={'Origin':u,'X-Go2':'1'}
d=wave.open('build/interaction/pick16.wav').readframes(160000)
print(requests.post(u+'/voice',data=d,headers=headers).text)
for name in ('wave','wave2'):
    v=cv2.VideoCapture('build/interaction/'+name+'.mp4')
    for i in range(510):
        ok,b=v.read()
        if i%4: continue
        reply=requests.post(u+'/hand',data=cv2.imencode('.jpg',b,[1,95])[1].tobytes(),headers=headers)
        if '/' in reply.text: print(i,reply.text);break
        time.sleep(.1)
    else: print("no gesture")
PY
tail -4 docs/experiments/http2.log
