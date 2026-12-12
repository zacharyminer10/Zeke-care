"""Native (App Store app) features, tested with a stand-in for Capacitor's native bridge.

    python3 tools/build.py
    python3 tests/native_test.py                      # tests dist/store (native) and dist/family (must ignore the bridge)
    python3 tests/native_test.py --store X.html --family Y.html

The stand-in (MOCK below) records every call the page makes and keeps its "files" in a localStorage key of its own,
so they survive a reload and a simulated iOS storage clear (which removes only the app's own storage). It can't
prove the real iOS plugins behave as documented: that needs a device (TestFlight).
"""
import sys, os, json, tempfile, shutil, datetime
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import regression as R
from regression import check, serve, clear, setup

ROOT = R.ROOT
MOCK = r"""
(function(){
  var K='__mockfs__',calls=window.__calls=[];
  function files(){try{return JSON.parse(localStorage.getItem(K)||'{}')}catch(e){return {}}}
  function put(f){localStorage.setItem(K,JSON.stringify(f))}
  function key(o){return (o.directory||'')+':'+o.path}
  function rec(n,o){calls.push({fn:n,o:JSON.parse(JSON.stringify(o||{}))})}
  var FS={
    writeFile:function(o){rec('Filesystem.writeFile',{path:o.path,directory:o.directory,n:(o.data||'').length});var f=files();f[key(o)]=o.data;put(f);return Promise.resolve({uri:'file://'+o.path})},
    readFile:function(o){rec('Filesystem.readFile',o);var f=files();return key(o) in f?Promise.resolve({data:f[key(o)]}):Promise.reject(new Error('File does not exist'))},
    deleteFile:function(o){rec('Filesystem.deleteFile',o);var f=files();if(!(key(o) in f))return Promise.reject(new Error('File does not exist'));delete f[key(o)];put(f);return Promise.resolve()},
    rename:function(o){rec('Filesystem.rename',o);var f=files(),a=(o.directory||'')+':'+o.from,b=(o.toDirectory||o.directory||'')+':'+o.to;if(!(a in f))return Promise.reject(new Error('File does not exist'));f[b]=f[a];delete f[a];put(f);return Promise.resolve()}};
  var pend=window.__pending=JSON.parse(localStorage.getItem('__mockln__')||'[]');
  function savePend(){localStorage.setItem('__mockln__',JSON.stringify(pend))}
  var LN={
    requestPermissions:function(){rec('LocalNotifications.requestPermissions');if(window.__permReq)window.__perm=window.__permReq;return Promise.resolve({display:window.__perm||'granted'})},
    checkPermissions:function(){rec('LocalNotifications.checkPermissions');return Promise.resolve({display:window.__perm||'granted'})},
    schedule:function(o){rec('LocalNotifications.schedule',{n:o.notifications.length});o.notifications.forEach(function(n){pend=pend.filter(function(p){return p.id!==n.id});pend.push(JSON.parse(JSON.stringify(n)))});window.__pending=pend;savePend();return Promise.resolve({notifications:o.notifications.map(function(n){return{id:n.id}})})},
    getPending:function(){rec('LocalNotifications.getPending');return Promise.resolve({notifications:pend.map(function(p){return{id:p.id,title:p.title,body:p.body,schedule:p.schedule,extra:p.extra}})})},
    cancel:function(o){rec('LocalNotifications.cancel',{n:o.notifications.length});var ids=o.notifications.map(function(n){return n.id});pend=pend.filter(function(p){return ids.indexOf(p.id)<0});window.__pending=pend;savePend();return Promise.resolve()},
    addListener:function(ev,fn){rec('LocalNotifications.addListener',{ev:ev});(window.__lnl=window.__lnl||{})[ev]=fn;return Promise.resolve({remove:function(){}})}};
  window.Capacitor={isNativePlatform:function(){return true},getPlatform:function(){return 'ios'},Plugins:{Filesystem:FS,LocalNotifications:LN}};
})();
"""


def evict(pg):
    """What iOS does when it clears a web view's storage: the app's localStorage and databases go, the app's own files stay."""
    pg.evaluate("""() => new Promise(res => {
        Object.keys(localStorage).filter(k => k.indexOf('__mock') !== 0).forEach(k => localStorage.removeItem(k));
        var dbs = [KEY + '-log', KEY + '-media'], n = dbs.length;
        try { if (LDB) LDB.close(); if (MDB) MDB.close(); } catch (e) {}
        window.removeEventListener('pagehide', save);
        save = function(){};  // the page is about to be thrown away; don't let it write again
        dbs.forEach(d => { var r = indexedDB.deleteDatabase(d); r.onsuccess = r.onerror = r.onblocked = () => { if (--n === 0) res(); }; });
    })""")


def files(pg):
    return pg.evaluate("JSON.parse(localStorage.getItem('__mockfs__')||'{}')")


def calls(pg, prefix=''):
    return [c for c in pg.evaluate('window.__calls||[]') if c['fn'].startswith(prefix)]


def main():
    a = sys.argv[1:]
    store = a[a.index('--store') + 1] if '--store' in a else os.path.join(ROOT, 'dist', 'store', 'index.html')
    family = a[a.index('--family') + 1] if '--family' in a else os.path.join(ROOT, 'dist', 'family', 'index.html')
    tmp = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmp, 's')); os.makedirs(os.path.join(tmp, 'f'))
    shutil.copy(store, os.path.join(tmp, 's', 'index.html')); shutil.copy(family, os.path.join(tmp, 'f', 'index.html'))
    srv, U = serve(tmp)
    n = datetime.datetime.now()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=R.CHROME, args=['--no-sandbox']) if R.CHROME else p.chromium.launch()

        def page(native=True, hour=11, minute=0):
            ctx = b.new_context(viewport={'width': 1080, 'height': 810})
            if native: ctx.add_init_script(MOCK)
            pg = ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.clock.install(time=datetime.datetime(n.year, n.month, n.day, hour, minute))
            return pg, errs

        # NW. the web builds never use the native bridge, even if something like it were present
        for name, url in [('family', U + 'f/index.html'), ('App Store web', U + 's/index.html')]:
            pg, errs = page(native=(name == 'family'))
            setup(pg, url); pg.evaluate("S.notif='on';save()"); pg.clock.run_for(5000)
            check(f'NW1 {name}: NAT is off', pg.evaluate('NAT') is None)
            check(f'NW2 {name}: no native calls and no shadow copy', not calls(pg) and not files(pg) if name == 'family' else not pg.evaluate('typeof SHD!=="undefined"&&SHD.ready'))
            pg.click('[data-st="1"]'); pg.wait_for_timeout(150)
            check(f'NW4 {name}: Settings has no "Notifications when the app is closed" switch', pg.is_visible('#st') and pg.locator('#stnfrow').count() == 0)
            check(f'NW3 {name}: no script errors', not errs, '; '.join(errs[:3]))
            pg.context.close()

        # NS. safe storage: a shadow copy in the app's own files, restored after iOS clears the web view's storage
        pg, errs = page()
        setup(pg, U + 's/index.html')
        check('NS0 App Store app sees the native bridge', pg.evaluate('!!NAT&&!!NAT.Filesystem'))
        pg.evaluate("S.stock.push({id:601,name:'Gauze',qty:10,low:2});S.tasks.push({id:701,name:'Wipe down equipment',periods:[],every:1,last:1,needs:[]});lg('Changed','test entry for the log');save()")
        pg.clock.run_for(2500); pg.wait_for_timeout(200)
        f = files(pg)
        cur = json.loads(f.get('LIBRARY:ezaide/data.json', 'null') or 'null')
        check('NS1 a full copy is written to Library/ezaide/data.json about 2 s after a change',
              bool(cur) and cur['app'] == 'ezaide' and any(t['name'] == 'Wipe down equipment' for t in cur['state']['tasks'])
              and any(r['d'] == 'test entry for the log' for r in cur['state']['log']), str(list(f)))
        check('NS2 written to a temporary file first, then renamed into place', [c['fn'] for c in calls(pg, 'Filesystem.')][-4:] ==
              ['Filesystem.writeFile', 'Filesystem.deleteFile', 'Filesystem.rename', 'Filesystem.rename'] and 'LIBRARY:ezaide/data.tmp' not in f)
        w = len(calls(pg, 'Filesystem.writeFile')); pg.evaluate('save()'); pg.clock.run_for(5000); pg.wait_for_timeout(200)
        check('NS3 nothing changed: no new write', len(calls(pg, 'Filesystem.writeFile')) == w)
        pg.evaluate("S.stock[0].qty=9;save()"); pg.clock.run_for(2500); pg.wait_for_timeout(200)
        f = files(pg)
        check('NS4 a change writes again and keeps the one before as data.prev.json', len(calls(pg, 'Filesystem.writeFile')) == w + 1 and 'LIBRARY:ezaide/data.prev.json' in f
              and json.loads(f['LIBRARY:ezaide/data.json'])['state']['stock'][0]['qty'] == 9, f"writes {len(calls(pg, 'Filesystem.writeFile'))} vs {w}, files {list(f)}")
        pg.evaluate("S.stock[0].qty=8;save()")
        pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:function(){return true}});document.dispatchEvent(new Event('visibilitychange'))")
        pg.wait_for_timeout(300)
        check('NS5 going to the background writes at once (no 2 s wait)', json.loads(files(pg)['LIBRARY:ezaide/data.json'])['state']['stock'][0]['qty'] == 8)
        pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:function(){return false}})")
        pg.clock.run_for(3000); pg.wait_for_timeout(200); w = len(calls(pg, 'Filesystem.writeFile'))
        for _ in range(4):
            pg.mouse.click(540, 300); pg.keyboard.press('Shift'); pg.clock.run_for(2500); pg.wait_for_timeout(100)
        check('NS18 tapping around without changing anything writes no new copy', len(calls(pg, 'Filesystem.writeFile')) == w, f"{len(calls(pg, 'Filesystem.writeFile'))} vs {w}")
        pg.evaluate("IDBUP.log=0;S.stock[0].qty=7;Object.defineProperty(document,'hidden',{configurable:true,get:function(){return true}});document.dispatchEvent(new Event('visibilitychange'))")
        pg.wait_for_timeout(300)
        check('NS19 no copy is written before the Log and photos have been read back on opening', len(calls(pg, 'Filesystem.writeFile')) == w)
        pg.evaluate("IDBUP.log=1;Object.defineProperty(document,'hidden',{configurable:true,get:function(){return false}});S.stock[0].qty=8;save()")
        pg.clock.run_for(2500); pg.wait_for_timeout(200)

        evict(pg); pg.reload(); pg.wait_for_timeout(1200); clear(pg)
        check('NS6 after iOS clears storage, the board comes back from the copy (tasks, supplies, Log)',
              pg.evaluate("S.people.length===1&&S.tasks.some(t=>t.id===701)&&S.stock[0].qty===8&&S.log.some(r=>r.d==='test entry for the log')"))
        check('NS7 ...with no welcome screen, a note, and a Log entry', not pg.is_visible('#fr') and pg.evaluate("S.log.some(r=>/restored from the copy/.test(r.d))"), str([pg.is_visible('#fr'), pg.evaluate("[].map.call(document.querySelectorAll('.modal.show'),m=>m.id)")]))
        pg.reload(); pg.wait_for_timeout(1200); clear(pg)
        check('NS8 the restored board is saved again in browser storage (and the Log in its database)', pg.evaluate("!!localStorage.getItem(KEY)&&S.log.some(r=>r.d==='test entry for the log')&&LDBOK"))
        check('NS9 an ordinary reopen doesn\'t restore again', pg.evaluate("S.log.filter(r=>/restored from the copy/.test(r.d)).length") == 1)

        # a half-written or damaged newest copy is skipped; the one before is used
        pg.clock.run_for(3000); pg.wait_for_timeout(200)
        pg.evaluate("var f=JSON.parse(localStorage.getItem('__mockfs__'));f['LIBRARY:ezaide/data.json']=f['LIBRARY:ezaide/data.json'].slice(0,200);localStorage.setItem('__mockfs__',JSON.stringify(f))")
        evict(pg); pg.reload(); pg.wait_for_timeout(1200); clear(pg)
        check('NS10 a damaged newest copy is skipped and the one before is restored', pg.evaluate("S.people.length===1&&S.tasks.some(t=>t.id===701)"))

        # Start fresh really erases: the saved copies and every lined-up reminder go too, so nothing brings the old board back
        pg.clock.run_for(3000); pg.wait_for_timeout(200)
        pg.evaluate("S.notif='on';NF.perm='granted';S.tasks.push({id:702,name:'Wipe check',at:['23:30'],periods:S.periods.map(p=>p.id)});save();nfSync&&nfSync()"); pg.wait_for_timeout(300)
        check('NS17a (setup) reminders are lined up before Start fresh', pg.evaluate("JSON.parse(localStorage.getItem('__mockln__')||'[]').length") > 0)
        pg.evaluate("wipeAll()"); pg.wait_for_timeout(300); pg.clock.run_for(3500); pg.wait_for_timeout(1500)
        check('NS17 Start fresh deletes the saved copies in the app\'s files', sorted(files(pg)) == [], str(sorted(files(pg))))
        check('NS17b Start fresh cancels every reminder lined up with iOS', pg.evaluate("JSON.parse(localStorage.getItem('__mockln__')||'[]').length") == 0)
        check('NS17c Start fresh opens the welcome screen with an empty board', pg.is_visible('#fr') and pg.evaluate('S.people.length===0'))
        evict(pg); pg.reload(); pg.wait_for_timeout(1200)
        check('NS11 after Start fresh, a storage clear starts empty (the erased board is not restored)', pg.is_visible('#fr') and pg.evaluate('S.people.length===0'))
        pg.clock.run_for(5000); pg.wait_for_timeout(200)
        check('NS12 an empty board never writes a copy on its own', sorted(files(pg)) == [], str(sorted(files(pg))))
        check('NS13 no script errors', not errs, '; '.join(errs[:3]))
        pg.context.close()

        # a new install with no copy yet, and a copy older than browser storage, are both left alone
        pg, errs = page()
        setup(pg, U + 's/index.html'); pg.clock.run_for(3000); pg.wait_for_timeout(200)
        check('NS14 first install: the first copy is written once there is a board', 'LIBRARY:ezaide/data.json' in files(pg))
        pg.evaluate("var f=JSON.parse(localStorage.getItem('__mockfs__'));var c=JSON.parse(f['LIBRARY:ezaide/data.json']);c.state.people[0].name='Old copy';c.at=new Date(Date.now()-3600e3).toISOString();f['LIBRARY:ezaide/data.json']=JSON.stringify(c);delete f['LIBRARY:ezaide/data.prev.json'];localStorage.setItem('__mockfs__',JSON.stringify(f))")
        pg.reload(); pg.wait_for_timeout(1200); clear(pg)
        check('NS15 a copy older than browser storage is not restored over it', pg.evaluate("S.people[0].name") == 'Owner')
        check('NS16 no script errors', not errs, '; '.join(errs[:3]))
        pg.context.close()

        # NR. real reminders: scheduled iOS notifications for the next 48 hours, by the in-app due rules
        pg, errs = page()
        setup(pg, U + 's/index.html')
        def pend():
            pg.clock.run_for(2000); pg.wait_for_timeout(250)
            return pg.evaluate("(window.__pending||[]).map(function(n){var d=new Date(n.schedule.at);return{id:n.id,title:n.title,body:n.body,at:d.getTime(),fg:n.foreground,key:n.extra&&n.extra.key}}).sort(function(a,b){return a.at-b.at})")
        pg.evaluate("S.tasks.push({id:801,name:'Evening meds',periods:[],every:0,at:['08:00','20:00'],needs:[]});save()")
        check('NR1 nothing is scheduled before alerts are turned on', not pend() and not calls(pg, 'LocalNotifications.schedule'))
        pg.evaluate("answerNA(true)")
        ps = pend()
        exp = pg.evaluate("(function(){var k=S.dayKey,h=function(d,x){var c=calKey(addDays(k,d),x).split('-'),m=mins(x);return new Date(+c[0],+c[1]-1,+c[2],Math.floor(m/60),m%60).getTime()};var o=[];for(var d=0;d<9;d++)['08:00','20:00'].forEach(function(x){o.push(h(d,x))});o=o.filter(function(t){return t>Date.now()&&t<=Date.now()+7*864e5});o.push(o[o.length-1]+60000);return o})()")
        check('NR2 turning alerts on asks iOS, then schedules each set time in the next 7 days, plus a last “open EZAide” note', calls(pg, 'LocalNotifications.requestPermissions') and [x['at'] for x in ps] == exp and len(exp) >= 14 and ps[-1]['key'] == 'w:last' and 'Open EZAide' in ps[-1]['title'], f'{[x["at"] for x in ps]} vs {exp}')
        check('NR3 a notification says the task name and its time, and stays off screen while the app is open',
              ps and ps[0]['title'] == 'Evening meds' and ps[0]['body'].startswith('Due at ') and all(x['fg'] is False for x in ps))
        pg.evaluate("S.cdone['801@20:00']=true;save()")
        ps2 = pend()
        check("NR4 checking off today's 8 PM removes only that reminder", len(ps2) == len(ps) - 1 and ps[0]['at'] not in [x['at'] for x in ps2])
        pg.evaluate("delete S.cdone['801@20:00'];var w=keyWd(calKey(addDays(S.dayKey,1),'18:00'));S.tasks.push({id:802,name:'Bath',periods:[],every:0,at:['18:00'],days:[w],needs:[]});S.tasks.push({id:803,name:'Call pharmacy',once:true,date:S.dayKey,time:'15:00',periods:[],needs:[]});save()")
        ps3 = pend()
        check('NR5 days of the week are respected (Bath only tomorrow), and a timed one-time task is included',
              [x['title'] for x in ps3].count('Bath') == 1 and any(x['title'] == 'Call pharmacy' for x in ps3))
        pg.evaluate("S.tasks.push({id:804,name:'Suction',cares:true,cw:[],periods:[],every:0,at:['14:00'],needs:[]},{id:805,name:'Diaper',cares:true,cw:[],periods:[],every:0,at:['14:00'],needs:[]});save()")
        ps4 = pend(); cc = [x for x in ps4 if 'cares' in x['title']]
        check('NR6 cares: one reminder per cares time, listing what is in it', len(cc) >= 1 and cc[0]['title'].endswith('cares') and 'Suction' in cc[0]['body'] and 'Diaper' in cc[0]['body']
              and not any(x['title'] in ('Suction', 'Diaper') for x in ps4))
        pg.evaluate("S.dueMode='off';save()")
        check('NR7 the in-app chime setting (Off) is separate: reminders stay', len(pend()) == len(ps4))
        pg.evaluate("S.dueMode='sound';S.notif='off';save()")
        check('NR8 notifications Off removes every reminder, and On brings them back', pend() == [] and (pg.evaluate("S.notif='on';save()") or len(pend()) == len(ps4)))
        pg.evaluate("S.tasks.push({id:806,name:'Every half hour',periods:[],every:0,at:Array.from({length:48},function(_,i){return String(Math.floor(i/2)).padStart(2,'0')+':'+(i%2?'30':'00')}),needs:[]});save()")
        ps5 = pend()
        check('NR9 never more than 60 at once (iOS keeps 64): the 59 soonest, then the “open EZAide” note', len(ps5) == 60 and ps5 == sorted(ps5, key=lambda x: x['at']) and ps5[-1]['key'] == 'w:last')
        pg.evaluate("S.nfNames=false;save()"); ps6 = pend()
        check('NR17 with task names off the lock screen shows only “Task due” and the time (cares too)', ps6 and not any(x['title'] in ('Evening meds', 'Bath', 'Suction') or 'Suction' in x['body'] for x in ps6) and any(x['body'].startswith('Task due at') for x in ps6) and any(x['body'].startswith('Cares due at') for x in ps6))
        pg.evaluate("S.nfNames=true;save()"); pend()
        n_sched = len(calls(pg, 'LocalNotifications.schedule')); pg.evaluate('save()'); pend()
        check('NR10 nothing changed: iOS is not asked again', len(calls(pg, 'LocalNotifications.schedule')) == n_sched)
        pg.evaluate("S.tasks=S.tasks.filter(function(t){return t.id!==806});var d=new Date(Date.now()-60000);S.tasks.push({id:807,name:'Feed',periods:[],every:0,at:[String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')],needs:[]});S.alerted={};save()")
        pg.evaluate("window.__lnl&&window.__lnl.localNotificationActionPerformed({notification:{id:1}})"); pg.clock.run_for(500); pg.wait_for_timeout(200)
        check('NR11 tapping a notification opens the app on the due pop-up', pg.is_visible('#due') and 'Feed' in pg.inner_text('#duel'))
        clear(pg)
        pg.evaluate("window.__perm='denied'"); pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:function(){return false}});document.dispatchEvent(new Event('visibilitychange'))")
        check('NR12 if alerts are later switched off in iOS Settings, reminders are cleared on return to the app', pend() == [])
        check('NR13 no script errors', not errs, '; '.join(errs[:3]))
        pg.context.close()

        # NA. Settings > Alerts: a switch for notifications when the app is closed, so "Not now" can be undone
        pg, errs = page(); pg.add_init_script("window.__perm='prompt';window.__permReq='granted'")
        setup(pg, U + 's/index.html'); pg.evaluate("S.tasks.push({id:801,name:'Evening meds',periods:[],every:0,at:['20:00'],needs:[]});answerNA(false)")
        pg.clock.run_for(2000); pg.wait_for_timeout(200)
        pg.click('[data-st="1"]'); pg.wait_for_timeout(150)
        check('NA1 after "Not now", Settings shows the switch set to Off', pg.is_visible('#stnfrow') and 'on' in (pg.get_attribute('[data-nfm="off"]', 'class') or '') and not pg.evaluate('(window.__pending||[]).length'))
        os.makedirs('/tmp/shots', exist_ok=True); pg.locator('#st .card').screenshot(path='/tmp/shots/settings-off.png')
        pg.click('[data-nfm="on"]'); pg.clock.run_for(2000); pg.wait_for_timeout(250)
        check('NA2 turning it On asks iOS, schedules reminders and logs who did it', pg.evaluate("S.notif") == 'on' and calls(pg, 'LocalNotifications.requestPermissions')
              and pg.evaluate('(window.__pending||[]).length') >= 1 and pg.evaluate("S.log.some(r=>/closed turned on/.test(r.d))") and 'on' in (pg.get_attribute('[data-nfm="on"]', 'class') or ''))
        pg.locator('#st .card').screenshot(path='/tmp/shots/settings-on.png')
        pg.click('[data-nfm="off"]'); pg.clock.run_for(2000); pg.wait_for_timeout(250)
        check('NA3 turning it Off removes every reminder', pg.evaluate("S.notif") == 'off' and not pg.evaluate('(window.__pending||[]).length'))
        pg.evaluate("window.__perm='denied';window.__permReq='denied';NF.perm='denied'"); pg.click('[data-nfm="on"]'); pg.clock.run_for(1000); pg.wait_for_timeout(200)
        check('NA4 if iOS blocks notifications, Settings says how to allow them', 'iOS Settings' in pg.inner_text('#stnff'))
        pg.locator('#st .card').screenshot(path='/tmp/shots/settings-blocked.png')
        check('NA5 no script errors', not errs, '; '.join(errs[:3]))
        pg.context.close()

        pg, errs = page(); pg.add_init_script("window.__perm=localStorage.getItem('__p')||'prompt';window.__permReq='granted'")
        setup(pg, U + 's/index.html'); pg.evaluate("S.tasks.push({id:801,name:'Evening meds',periods:[],every:0,at:['20:00'],needs:[]});S.notif='on';save();localStorage.setItem('__p','prompt')")
        pg.reload(); pg.wait_for_timeout(800); clear(pg); pg.clock.run_for(2000); pg.wait_for_timeout(250)
        check('NR15 alerts turned on elsewhere (tester site, backup): iOS is asked on this device, then reminders are scheduled',
              calls(pg, 'LocalNotifications.requestPermissions') and calls(pg, 'LocalNotifications.schedule') and pg.evaluate('(window.__pending||[]).length') >= 1)
        check('NR15b no script errors', not errs, '; '.join(errs[:3]))
        pg.context.close()

        pg, errs = page(); pg.add_init_script("window.__perm='denied'")
        setup(pg, U + 's/index.html'); pg.evaluate("S.tasks.push({id:801,name:'Evening meds',periods:[],every:0,at:['20:00'],needs:[]});answerNA(true)")
        pg.clock.run_for(2000); pg.wait_for_timeout(250)
        check('NR14 if iOS says no, alerts are marked denied and nothing is scheduled', pg.evaluate("S.notif") == 'denied' and not calls(pg, 'LocalNotifications.schedule'))
        pg.evaluate("window.__perm='granted';Object.defineProperty(document,'hidden',{configurable:true,get:function(){return false}});document.dispatchEvent(new Event('visibilitychange'))")
        pg.clock.run_for(2000); pg.wait_for_timeout(250)
        check('NR16 allowed later in iOS Settings: back in the app, alerts come back on and reminders are scheduled', pg.evaluate("S.notif") == 'on' and pg.evaluate('(window.__pending||[]).length') >= 1)
        pg.context.close()

        b.close()
    srv.shutdown()
    bad = [r for r in R.results if not r[1]]
    print(f'\n{len(R.results) - len(bad)}/{len(R.results)} passed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
