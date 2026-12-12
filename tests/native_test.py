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
    requestPermissions:function(){rec('LocalNotifications.requestPermissions');return Promise.resolve({display:window.__perm||'granted'})},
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

        # Start fresh really erases: the copy is replaced, so a later storage clear doesn't bring the old board back
        pg.clock.run_for(3000); pg.wait_for_timeout(200)
        pg.evaluate("shdWipe();blankState();save()"); pg.clock.run_for(2500); pg.wait_for_timeout(300)
        evict(pg); pg.reload(); pg.wait_for_timeout(1200)
        check('NS11 after Start fresh, a storage clear starts empty (the erased board is not restored)', pg.is_visible('#fr') and pg.evaluate('S.people.length===0'))
        pg.clock.run_for(5000); pg.wait_for_timeout(200)
        check('NS12 an empty board never overwrites a saved copy on its own', json.loads(files(pg)['LIBRARY:ezaide/data.json'])['state']['people'] == [])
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

        b.close()
    srv.shutdown()
    bad = [r for r in R.results if not r[1]]
    print(f'\n{len(R.results) - len(bad)}/{len(R.results)} passed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
