import cv2,numpy as np,json,csv
from pathlib import Path
p=Path(__file__).parent;c=cv2.VideoCapture(str(next(p.glob('*.mp4'))));prev=None;out=[];idx=0
while True:
 ok,f=c.read()
 if not ok:break
 gray=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY);t=c.get(cv2.CAP_PROP_POS_MSEC)/1000
 if prev is not None and 4.8<=t<=6.1:
  mask=np.zeros(gray.shape,np.uint8);mask[260:800,20:450]=255;mask[370:610,100:360]=0
  pts=cv2.goodFeaturesToTrack(prev,250,.01,8,mask=mask)
  q,st,err=cv2.calcOpticalFlowPyrLK(prev,gray,pts,None)
  u=pts[st[:,0]==1];v=q[st[:,0]==1];H,inl=cv2.findHomography(u,v,cv2.RANSAC,2.0)
  mask[:]=0;mask[425:550,145:325]=255
  rp=cv2.goodFeaturesToTrack(prev,100,.02,5,mask=mask);rq,rs,re=cv2.calcOpticalFlowPyrLK(prev,gray,rp,None)
  rp=rp[rs[:,0]==1];rq=rq[rs[:,0]==1]
  if H is not None:
   prediction=cv2.perspectiveTransform(rp.reshape(-1,1,2),H).reshape(-1,2);res=rq.reshape(-1,2)-prediction
   out.append({'frame':idx,'pts_s':t,'floor_inliers':int(inl.sum()),'robot_features':len(rp),'median_residual_x_px':float(np.median(res[:,0])),'median_residual_y_px':float(np.median(res[:,1])),'median_residual_norm_px':float(np.median(np.linalg.norm(res,axis=1)))})
 prev=gray;idx+=1
(p/'video_motion_pixels.json').write_text(json.dumps({'method':'Pairwise LK features; floor-plane RANSAC homography outside robot ROI; robot ROI includes nonrobot pixels and elevated parts: diagnostic only, not calibrated metric displacement or proven visibility bound. OpenCV tail PTS zero excluded.','rows':out},indent=2))
for r in out:
 if r['frame']%3==0:print(r)
