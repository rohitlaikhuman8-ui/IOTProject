"""Install a registered node's isolated candidate into its inactive OTA slot.

Backs up private metadata under work/, verifies MAC/layout/current confirmed image,
verifies inactive image and unchanged boot/NVS before selecting NEW. Does not
format LittleFS or publish a fleet manifest. Confirmation must be checked after boot.
Defaults to Node1 for compatibility. Other commissioned boards require --node.
"""
import argparse,binascii,hashlib,json,re,struct,subprocess,sys
from pathlib import Path
from fleet_hardware import NODES, registered_node, read_installation_status
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--port',default='COM5')
p.add_argument('--node',type=registered_node,default='esp32-d01de2f4e9d4')
p.add_argument('--image',required=True)
p.add_argument('--sha256',required=True)
p.add_argument('--known-good',required=True,help='Exact currently confirmed image')
p.add_argument('--known-good-sha256',default='5b4bef9684908a5085a9e23f904b2fc8207ea36a3c9031b215822f7c15cf6647')
p.add_argument('--baseline',required=True,help='Acknowledged pre-install capture directory')
p.add_argument('--output',required=True,help='NEW directory under ignored work/')
p.add_argument('--verify-staged',action='store_true',help='Resume a fully written image: skip application writes, but require full target/current-image and metadata verification before selection')
a=p.parse_args()
workspace=Path(__file__).resolve().parent.parent
root=Path(a.output).resolve()
if not root.is_relative_to(workspace/'work'):p.error('Private output must be under work/')
if not re.fullmatch('[0-9a-f]{64}',a.sha256):p.error('Expected SHA-256 is required')
source=Path(a.image).resolve();known=Path(a.known_good).resolve()
data=source.read_bytes()
assert 0<len(data)<=0x140000 and hashlib.sha256(data).hexdigest()==a.sha256
assert re.fullmatch('[0-9a-f]{64}',a.known_good_sha256)
assert hashlib.sha256(known.read_bytes()).hexdigest()==a.known_good_sha256
b=json.loads((Path(a.baseline)/'metadata.json').read_text(encoding='utf-8'))
assert b['nodeId']==a.node and b['result'].startswith('CAPTURE COMPLETE')
assert b['serialBefore']['calibration']['revision']==NODES[a.node][2], 'Unexpected saved calibration'
assert b['originalNetworkRestored'] and b['portalStatusBeforeExport']['pending']==0
assert hashlib.sha256((Path(a.baseline)/'log.ndjson').read_bytes()).hexdigest()==b['exportSha256']
preflight=read_installation_status(a.port,a.node)
assert preflight['calibration']==b['serialBefore']['calibration'], 'Saved calibration changed since baseline'
root.mkdir(parents=True,exist_ok=False)
(root/'preflight-status.json').write_text(json.dumps(preflight,indent=2),encoding='utf-8')
loader=workspace/'.build/pio/packages/tool-esptoolpy/esptool.py'
def run(cmd,label,after='no_reset'):
 path=root/(label+'.log');assert not path.exists()
 with path.open('w',encoding='utf-8') as f:r=subprocess.run([sys.executable,str(loader),'--chip','esp32','--port',a.port,'--baud','115200','--after',after]+cmd,stdout=f,stderr=subprocess.STDOUT)
 text=path.read_text(encoding='utf-8',errors='replace')
 if r.returncode or 'MAC: '+NODES[a.node][1] not in text:raise RuntimeError(label+': '+text[-350:])
 return text
def read(label):
 for attempt in range(2):
  path=root/(label+f'-{attempt}-private.bin')
  try:run(['read_flash','0','65536',str(path)],label+f'-{attempt}');b=path.read_bytes();assert len(b)==65536;return b
  except Exception:
   if attempt:raise
   print('Retrying metadata read once; no selection write yet',flush=True)
def layout(b):
 parts=[]
 for off in range(0x8000,0x8c00,32):
  magic,typ,sub,addr,size=struct.unpack_from('<HBBII',b,off)
  if magic!=0x50aa:break
  parts.append((typ,sub,addr,size))
 for part in [(0,16,0x10000,0x140000),(0,17,0x150000,0x140000),(1,0,0xe000,0x2000),(1,130,0x290000,0x160000),(1,2,0x9000,0x5000)]:assert part in parts
 entries=[]
 for sector in range(2):
  seq,state,crc=struct.unpack_from('<I20xII',b,0xe000+sector*4096);valid=crc==(binascii.crc32(struct.pack('<I',seq),0xffffffff)&0xffffffff)
  entries.append({'sector':sector,'sequence':seq,'state':state,'crcValid':valid,'slot':(seq-1)%2})
 candidates=[e for e in entries if e['crcValid'] and e['sequence'] not in (0,0xffffffff) and e['state'] not in (3,4)];assert candidates
 active=max(candidates,key=lambda e:e['sequence']);assert active['state']==2,'Current slot must be confirmed'
 return entries,active
resumed=False
try:
 boot=read('before');entries,active=layout(boot);address=0x10000+active['slot']*0x140000;target=0x10000+(1-active['slot'])*0x140000
 run(['verify_flash',hex(address),str(known)],'confirmed-production-verify');print(NODES[a.node][0]+' MAC, layout and confirmed current slot verified',flush=True)
 if a.verify_staged:print('Verifying already staged image; application writes skipped, all activation gates retained',flush=True)
 for off in (() if a.verify_staged else range(0,len(data),0x40000)):
  part=root/f'image-{off:08x}.bin';part.write_bytes(data[off:off+0x40000]);print('Writing inactive section '+hex(target+off),flush=True)
  for attempt in range(2):
   try:assert 'Hash of data verified.' in run(['write_flash','-z',hex(target+off),str(part)],f'write-{off:08x}-{attempt}');break
   except Exception:
    if attempt:raise
    print('Retrying inactive section once; confirmed slot preserved',flush=True)
 run(['verify_flash',hex(target),str(source)],'whole-image-verify');run(['verify_flash',hex(address),str(known)],'confirmed-slot-after-stage-verify');after=read('after-stage');assert after==boot,'Boot/NVS/metadata changed during staging'
 seq=max(e['sequence'] for e in entries if e['crcValid'] and e['sequence']!=0xffffffff)+1
 while (seq-1)%2==active['slot']:seq+=1
 assert seq<0xffffffff
 crc=binascii.crc32(struct.pack('<I',seq),0xffffffff)&0xffffffff;sector=struct.pack('<I20sII',seq,b'\xff'*20,0,crc)+b'\xff'*(4096-32)
 selection=root/'new-selection.bin';selection.write_bytes(sector)
 evidence={'nodeId':a.node,'previousEntries':entries,'previousActive':active,'targetAddress':target,'newSequence':seq,'state':'NEW','imageBytes':len(data),'imageSha256':hashlib.sha256(data).hexdigest(),'knownGoodPreserved':True,'knownGoodSha256':a.known_good_sha256,'bootNvsPartitionMetadataUnchangedDuringStage':True,'filesystemWrites':'none; retained logs exported separately','selectionWriteVerified':False}
 (root/'install.json').write_text(json.dumps(evidence,indent=2))
 text=run(['write_flash','-z',hex(0xe000+(1-active['sector'])*4096),str(selection)],'activate-verified-image','hard_reset');resumed=True;assert 'Hash of data verified.' in text
 evidence['selectionWriteVerified']=True;(root/'install.json').write_text(json.dumps(evidence,indent=2));print(NODES[a.node][0]+' isolated TLS candidate selected NEW; observing health confirmation is required',flush=True)
except BaseException:
 if not resumed:
  try:run(['read_mac'],'resume-after-failure','hard_reset')
  except Exception:print('USB recovery resume failed; keep power connected',flush=True)
 raise
