from pathlib import Path
import json,hashlib,importlib.util
ROOT=Path('/home/nhomtote/robot_ws');P=ROOT/'logs/nav2_evidence_registry_20261024'
spec=importlib.util.spec_from_file_location('registry',P/'stage/mobile_app/backend/navigation_evidence.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def ref(p):return {'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
m=json.loads((ROOT/'logs/nav2_acceptance_20261024/evidence_for_web.json').read_text())
oldsha='023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec';newsha='2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106'
f=P/'current_map_evidence.json';f.write_text(json.dumps({'map_sha256':oldsha,'map_yaml':str(ROOT/'maps/totet_20261010_102243.yaml'),'historical':ref(ROOT/'logs/mit_web_authority_20261020/nav2_completion/operator_map_acceptance.txt'),'restoration':ref(ROOT/'logs/nav2_restore_old_map_20261024/selected_map_evidence.json'),'operator_current_statement':'Nav2 READY, AMCL LOCALIZED,8/8 ACTIVE; map totet_20261010_102243.yaml; robotIDLE noGoal (latestuserrequest)','limitations':'Operator still explicitly attests currentphysicalfit/pose; localizationstatus alone is not independent pose accuracy. No signature.'},ensure_ascii=False,indent=2)+'\n')
old={**m['map_environment_verified'],**ref(f),'map_sha256':oldsha,'ready_for_operator_attestation':True,'missing_required_facts':[],'meaning':'Map10/10: acceptance lịch sử + yêu cầu khôi phục + operator báo LOCALIZED hiện tại. Operator tự xác nhận còn khớp.'}
new={**ref(ROOT/'logs/nav2_review_evidence_20261023/map_operator_acceptance.json'),'map_sha256':newsha,'ready_for_operator_attestation':False,'missing_required_facts':['Map23/10 đã bị operator loại cho vị trí hiện tại; chỉ dùng lại sau khi operator xác nhận môi trường tương ứng.'],'meaning':'Evidence đúngmap23/10, không thay cho map10/10; PARTIAL tại vị trí hiện tại.'}
doc={'version':1,'policy_id':'NAV2_010_FUNCTIONAL_STOP_20261024','common':{k:v for k,v in m.items() if k!='map_environment_verified'},'maps':{oldsha:old,newsha:new}}
mod.write_registry(doc,ROOT/'config/nav2_evidence_registry.json',ROOT)
print('Registry provisioned atomically; facts unchanged except new current-map reference record')
