// Public HTTPS relay; the room code is a shared bearer credential, not an account.
const ONLINE=150, RETENTION=30*86400, LIMIT=64;
const json=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
const hash=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('');
async function readBody(req){
 if(!req.headers.get('content-type')?.toLowerCase().startsWith('application/json'))throw Error('JSON requis');
 if(!req.body)throw Error('Corps absent');let reader=req.body.getReader(),bytes=0,chunks=[];
 for(;;){let {done,value}=await reader.read();if(done)break;bytes+=value.length;if(bytes>4096){await reader.cancel();throw Error('Corps trop grand')}chunks.push(value)}
 let b=new Uint8Array(bytes),pos=0;for(let c of chunks){b.set(c,pos);pos+=c.length}return JSON.parse(new TextDecoder().decode(b));
}
export default {async fetch(req,env){
 const u=new URL(req.url),path=u.pathname;
 if(path==='/'||path==='/mobile')return Response.redirect(new URL('/mobile/',u),302);
 if(path==='/health')return json({service:'pokedeck',version:2});
 if(!['/presence','/snapshot'].includes(path))return env.ASSETS.fetch(req);
 if(req.method!=='POST')return json({error:'POST requis'},405);
 if(req.headers.get('origin')&&req.headers.get('origin')!==u.origin)return json({error:'Origine interdite'},403);
 let d;try{d=await readBody(req);if(!d||typeof d.room!=='string'||d.room.length<12||d.room.length>100)throw Error('Code invalide');if(path==='/presence'&&(!/^[a-f0-9]{32}$/.test(d.id)||!/^[a-f0-9]{48}$/.test(d.secret)||typeof d.name!=='string'||typeof d.game!=='string'||typeof d.id!=='string'||typeof d.secret!=='string'))throw Error('Identifiants invalides')}catch(e){return json({error:e.message},400)}
 const room=await hash(d.room),now=Math.floor(Date.now()/1000),cut=now-RETENTION;
 try{
  if(path==='/presence'){
   const secret=await hash(d.secret),name=d.name.trim().slice(0,32)||'Dresseur',game=d.game.slice(0,100);
   // Atomic limit and identity check. Old inactive slots do not count towards limit.
   const q=await env.DB.prepare(`INSERT INTO presence(room,id,secret,name,game,seen)
   SELECT ?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM presence WHERE room=? AND id=?) OR (SELECT COUNT(*) FROM presence WHERE room=? AND seen>=?)<?
   ON CONFLICT(room,id) DO UPDATE SET name=excluded.name,game=excluded.game,seen=excluded.seen WHERE presence.secret=excluded.secret`).bind(room,d.id,secret,name,game,now,room,d.id,room,cut,LIMIT).run();
   if(!q.meta.changes)return json({error:'Identité incorrecte ou groupe complet'},403);
  }
  const {results}=await env.DB.prepare('SELECT id,name,game,seen FROM presence WHERE room=? AND seen>=? ORDER BY seen DESC LIMIT 64').bind(room,cut).all();
  const friends=results.filter(x=>path==='/snapshot'||x.id!==d.id).map(x=>({name:x.name,game:now-x.seen<ONLINE?x.game:'',online:now-x.seen<ONLINE}));
  return json({friends,status:'Connecté au groupe en ligne'});
 }catch(e){console.error('presence database error');return json({error:'Service temporairement indisponible'},503)}
},async scheduled(event,env,ctx){ctx.waitUntil(env.DB.prepare('DELETE FROM presence WHERE seen<?').bind(Math.floor(Date.now()/1000)-RETENTION).run())}};
