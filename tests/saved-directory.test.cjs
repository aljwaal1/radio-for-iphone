'use strict';
const fs=require('node:fs'), vm=require('node:vm'), test=require('node:test');
const assert=require('node:assert/strict');
const scope={URL,location:{href:'https://example.test/',origin:'https://example.test',hostname:'example.test',pathname:'/'}};
vm.createContext(scope);
vm.runInContext(fs.readFileSync('catalog.js','utf8'),scope);
const ref=(id,name='Extra',url='https://radio.example.test/live',category='talk')=>({id,name,url,category});
test('restores only selected directory stations with safe, usable metadata',()=>{
  const a='api-first',b='api-second',c='api-third';
  const records=[ref(a,' Extra '),ref(b,'Bad','http://example.test/live'),ref(c,'Unused')];
  const result=scope.restoreSavedDirectory(records,[b,a],[],new Set());
  assert.deepEqual(Array.from(result,s=>[s.id,s.name,s.streams[0]]),[[a,'Extra','https://radio.example.test/live']]);
});
test('favorites survive history clearing; remove an entry when no longer referenced',()=>{
  const first={id:'api-first',name:'Extra',streams:['https://radio.example.test/live'],category:'talk',fromDirectory:true};
  const second={id:'api-second',name:'Played',streams:['https://radio.example.test/other'],category:'music',fromDirectory:true};
  const stations=new Map([[first.id,first],[second.id,second]]);
  assert.deepEqual(Array.from(scope.directoryStoragePayload(stations,[first.id],[second.id]),s=>s.id),[first.id,second.id]);
  assert.deepEqual(Array.from(scope.directoryStoragePayload(stations,[first.id],[]),s=>s.id),[first.id]);
  assert.equal(scope.directoryStoragePayload(stations,[],[]).length,0);
});
test('rejects duplicates, unsafe urls, invalid ID, and built-in collisions',()=>{
  const records=[ref('api-first'),ref('api-first'),ref('api-bad','Wrong','javascript:alert(1)'),ref('api-has space'),ref('api-own'),ref('api-password','Wrong','https://user:pass@radio.example.test/live')];
  const recordsIds=records.map(s=>s.id);
  assert.deepEqual(Array.from(scope.restoreSavedDirectory(records,recordsIds,[],new Set(['api-own'])),s=>s.id),['api-first']);
});
