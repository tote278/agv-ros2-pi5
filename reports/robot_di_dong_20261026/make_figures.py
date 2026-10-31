from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch
from PIL import Image
R=Path(__file__).parent;D=R/'SO_DO_HE_THONG';D.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11})
def save(fig,name):
 fig.savefig(D/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(D/(name+'.svg'),bbox_inches='tight');plt.close(fig)
def box(ax,x,y,w,h,text,color='#dfecf7'):
 ax.add_patch(Rectangle((x,y),w,h,facecolor=color,edgecolor='#244866',linewidth=1.3));ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=10)
def arrow(ax,a,b,label=''):
 ax.add_patch(FancyArrowPatch(a,b,arrowstyle='->',mutation_scale=13,color='#244866'));ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+.12,label,ha='center',fontsize=9)
fig,ax=plt.subplots(figsize=(10,6));ax.set_xlim(-4,4);ax.set_ylim(-2.8,2.8);ax.axis('off')
# Screen horizontal = +Y left; dimensions scaled from configuration, no frame claim.
ax.add_patch(Rectangle((-2.6,-1.4),5.2,2.8,fill=False,edgecolor='#1976a3',linewidth=2,linestyle='--'))
for cx,label in [(-2.18,'L'),(2.18,'R')]:
 ax.add_patch(Rectangle((cx-.16,-.68),.32,1.36,facecolor='#333333',edgecolor='black'));ax.text(cx,0,label,color='white',ha='center',va='center')
ax.add_patch(Circle((0,0),.16,color='#72c4dd'));ax.text(.25,-.25,'O: tâm trục bánh',fontsize=9)
arrow(ax,(0,.2),(0,2.05),'+X tiến');arrow(ax,(-.3,0),(-3.35,0),'+Y trái')
ax.text(0,2.5,'KHUNG NGANG — sơ đồ hình học theo cấu hình',ha='center',weight='bold')
ax.text(1.05,.7,'+Z lên\nyaw trái: dương',fontsize=10)
ax.annotate('',xy=(-2.18,-1.75),xytext=(2.18,-1.75),arrowprops={'arrowstyle':'<->'});ax.text(0,-2.0,'Tâm bánh L–R: s = 218 mm',ha='center')
ax.text(0,-2.65,'Nét đứt: footprint X±70 / Y±130 mm. Bề rộng lốp chỉ minh họa.\nLiDAR trên thân (cao150mm); Pi, ESP32, driver, OLED, nguồn, siêu âm:\nvị trí XY từng module UNKNOWN — xem ảnh thật và sơ đồ khối riêng.',ha='center',fontsize=9)
save(fig,'01_khung_ngang')
fig,ax=plt.subplots(figsize=(10,5));ax.set_xlim(0,10);ax.set_ylim(0,6);ax.axis('off')
for args in [(0,4,2,1,'LiDAR C1\nUSB → /scan'),(0,2,2,1,'BNO055\nUART qua ESP32'),(0,0,2,1,'Encoder L/R\nA/B x2'),(3.6,2,2.5,1,'Raspberry Pi 5\nROS2 Jazzy'),(7.5,4,2.4,1,'Web / RViz\noperator'),(7.5,2,2.4,1,'ESP32 + driver\n2 × GA25'),(7.5,0,2.4,1,'OLED + INA219\nI²C Pi')]:box(ax,*args)
arrow(ax,(2,4.5),(3.6,2.7),'USB');arrow(ax,(2,2.5),(3.6,2.5),'R1 USB');arrow(ax,(2,.5),(3.6,2.3),'TEL');arrow(ax,(7.5,4.5),(6.1,2.8),'LAN / DDS');arrow(ax,(6.1,2.5),(7.5,2.5),'R1 có ACK');arrow(ax,(6.1,2.2),(7.5,.5),'I²C1')
save(fig,'02_khoi_phan_cung')
fig,ax=plt.subplots(figsize=(10,5));ax.set_xlim(0,10);ax.set_ylim(0,5);ax.axis('off')
box(ax,0,3,2,1,'UPS Waveshare 3S\n3 × Li-ion', '#e9edcb');box(ax,3,3,2.3,1,'Đầu ra 5 V / 5 A\n(cấu hình hệ thống)', '#e9edcb');box(ax,7,3,2.4,1,'Pi 5 + USB\nESP32 / LiDAR')
arrow(ax,(2,3.5),(3,3.5));arrow(ax,(5.3,3.5),(7,3.5));box(ax,0,.7,2.2,1,'Nguồn motor riêng\nGA25 danh định 12 V','#f5d7d2');box(ax,3.2,.7,2.2,1,'Cutoff vật lý\noperator quản lý','#f5d7d2');box(ax,7,.7,2.4,1,'Driver → motor L/R','#f5d7d2');arrow(ax,(2.2,1.2),(3.2,1.2));arrow(ax,(5.4,1.2),(7,1.2));ax.text(5,2.35,'Mass tham chiếu tín hiệu cần chung theo thiết kế; sơ đồ không xác nhận dây thực.\nKhông nối trực tiếp 12 V/5 V vào GPIO 3,3 V; bảo vệ/mức logic cần đối chiếu phần cứng.',ha='center',fontsize=10)
save(fig,'03_nguon')
fig,ax=plt.subplots(figsize=(10,6));ax.set_xlim(0,10);ax.set_ylim(0,6);ax.axis('off');box(ax,3.6,2,2.4,2,'ESP32\nUSB Pi:115200\nGPIO logic 3,3 V')
rows=[(0,4.4,'Driver trái\nPWM14 / IN18,19'),(0,2.4,'Driver phải\nPWM25 / IN26,27'),(0,.4,'Encoder L:A34 B35\nEncoder R:A32 B33'),(7,4.4,'BNO055 UART\nTX→16 / RX←17'),(7,2.4,'Siêu âm: pin xung đột\nXem bảng 3.2'),(7,.4,'Pi I²C1: OLED0x3C\nUPS INA2190x41')]
for x,y,t in rows:
 box(ax,x,y,3,1,t)
 if x==0:arrow(ax,(3,y+.5),(3.6,3))
 elif y>.5:arrow(ax,(6,3),(7,y+.5),'')
 else:
  box(ax,3.6,.4,2.4,1,'Pi: I²C bus1');arrow(ax,(6,.9),(7,.9),'I²C')
ax.text(5,5.8,'Theo firmware trên đĩa; không thay cho ảnh/bảng dây đã xác nhận',ha='center',weight='bold');ax.text(5,-.05,'OLED/INA219 nối Pi, không nối qua ESP32. Đường cuối là quan hệ hệ thống.',ha='center',fontsize=9)
save(fig,'04_tin_hieu')
fig,ax=plt.subplots(figsize=(11,6));ax.set_xlim(0,11);ax.set_ylim(0,7);ax.axis('off')
for args in [(0,5.5,2.3,1,'/scan LiDAR'),(0,3.5,2.3,1,'/odom encoder\n/imu/gyro_ekf'),(3.3,3.5,2.2,1,'EKF → TF\nodom→base_link'),(3.3,5.5,2.2,1,'SLAM hoặc AMCL\nmap→odom'),(6.5,5.5,2.4,1,'Navfn + DWB\nBT replanning1Hz'),(6.5,3.5,2.4,1,'Smoother / adapter\nNAV2 source'),(6.5,1.5,2.4,1,'MUX duy nhất\n/cmd_vel'),(3.3,1.5,2.2,1,'Bridge duy nhất\nUSB R1 / ACK'),(0,1.5,2.3,1,'ESP32 → motor\nTEL / encoder')]:box(ax,*args)
for a,b in [((2.3,6),(3.3,6)),((2.3,4),(3.3,4)),((4.4,4.5),(4.4,5.5)),((5.5,6),(6.5,6)),((7.7,5.5),(7.7,4.5)),((7.7,3.5),(7.7,2.5)),((6.5,2),(5.5,2)),((3.3,2),(2.3,2))]:arrow(ax,a,b)
ax.text(10,4,'Web/RViz\n→ API gate\n→ Goal\n\nSTOP\nưu tiên',ha='center');arrow(ax,(9.5,5),(8.9,6));arrow(ax,(9.5,3),(8.9,2))
ax.text(5.5,.4,'Mapping và Navigation là hai chế độ riêng. Không thêm publisher /cmd_vel.',ha='center');save(fig,'05_ros_data_flow')
fig,ax=plt.subplots(figsize=(10,4));ax.set_xlim(0,10);ax.set_ylim(0,4);ax.axis('off')
for x,t in [(0,'map'),(3,'odom'),(6,'base_link'),(8.3,'laser')]:box(ax,x,1.4,1.6,1,t)
arrow(ax,(1.6,1.9),(3,1.9),'SLAM / AMCL');arrow(ax,(4.6,1.9),(6,1.9),'EKF');arrow(ax,(7.6,1.9),(8.3,1.9),'tĩnh')
ax.text(5,3.2,'world: khái niệm tham chiếu toàn cục; không tự tạo thêm frame world',ha='center');ax.text(5,.5,'laser: launcher z=0,15 m; yaw=π. Chiều cao so sàn và z so base_link\nkhông tự đồng nhất nếu chưa đo cao độ gốc. Không tự sửa TF.',ha='center',fontsize=10);save(fig,'06_tf_tree')
fig,axes=plt.subplots(1,2,figsize=(10,5))
for ax,path,title in zip(axes,['maps/totet_20261010_102243.pgm','maps/final_navigation/totet_ekf_test_20261023_081441.pgm'],['Map10/10: Goal SUCCESS có log','Map23/10: bản đồ phòng đã lưu']):
 im=Image.open(path);ax.imshow(im,cmap='gray',vmin=0,vmax=255);ax.set_title(title,fontsize=11);ax.set_xlabel(f'{im.width} × {im.height} ô; resolution0,05 m/ô');ax.set_xticks([]);ax.set_yticks([])
save(fig,'07_ban_do_that')
# Preserve real photo contact sheet as source, without fabricated hardware detail.
import shutil
shutil.copy2('logs/nav2_acceptance_20261024/space_stop/video_contact_sheet.jpg',D/'08_video_stop_that.jpg')
shutil.copy2('mobile_app/test_reports/initialpose_lidar_20261011/live_1366x768.png',D/'09_web_historical.png')
shutil.copy2('logs/totet_ai_classroom_20261026/rates.png',D/'10_ai_simulation.png')
