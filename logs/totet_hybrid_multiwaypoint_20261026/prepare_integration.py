from pathlib import Path
p=Path(__file__).parent/'staging/mobile_app/backend/agv_mobile_api.py'
s=p.read_text()
def change(old,new):
 global s
 assert old in s,old[:100]
 s=s.replace(old,new,1)
change('def plan_rviz_path(self,point):','def plan_rviz_path(self,point,start=None):')
change("goal.planner_id='GridBased';goal.use_start=False", """goal.planner_id='GridBased';goal.use_start=start is not None
        if start is not None:
            goal.start.header=goal.goal.header
            goal.start.pose.position.x=start['x'];goal.start.pose.position.y=start['y']
            goal.start.pose.orientation.z,goal.start.pose.orientation.w=yaw_to_quaternion(start['yaw_deg'])[2:]""")
change('self.goal_id=None\n            self.active_goal',"self.goal_id=None\n            self.goal_terminal=None\n            self.active_goal")
change('            self.nav_state = state\n            self.action_phase',"""            self.goal_terminal={'generation':generation,'goal_id':self.goal_id,'state':state,
                                'error_code':locals().get('error_code'),'error_message':locals().get('error_message')}
            self.nav_state = state
            self.action_phase""")
change('                "goal_id": self.goal_id,','''                "goal_id": self.goal_id,
                "goal_generation": getattr(self,'goal_generation',0),
                "goal_terminal": dict(self.goal_terminal) if getattr(self,'goal_terminal',None) else None,''')
change('            self.command_tick()','''            self.command_tick()
            if getattr(self,'mission',None):
                try:self.mission.tick()
                except Exception as error:self.mission.interrupt('MISSION_WORKER_ERROR: '+str(error))''')
change('    def stop() -> dict[str, Any]:\n        if runtime.web_manual:', '''    def stop() -> dict[str, Any]:
        if getattr(runtime,'mission',None):runtime.mission.interrupt('OPERATOR_STOP',halt=False)
        if runtime.web_manual:''')
change('''    ) -> dict[str, Any]:
        require_auth(x_agv_token)
        if not runtime.mock:runtime.require_navigation_client('WEB',x_agv_token)''','''    ) -> dict[str, Any]:
        require_auth(x_agv_token)
        if (getattr(runtime,'mission',None) and runtime.mission.view()['state'] in
                ('AUTHORIZED','RUNNING_WAYPOINT','BETWEEN_WAYPOINTS','RETURNING_HOME')
                and not getattr(runtime,'_mission_dispatching',False)):
            raise HTTPException(409,detail={'code':'MISSION_ACTIVE','message':'Hủy/STOP nhiệm vụ trước Goal đơn.'})
        if not runtime.mock:runtime.require_navigation_client('WEB',x_agv_token)''')
change('    def nav_cancel() -> dict[str, Any]:\n        with runtime.command_lock:', '''    def nav_cancel() -> dict[str, Any]:
        if getattr(runtime,'mission',None):runtime.mission.interrupt('OPERATOR_NAV_CANCEL',halt=False)
        with runtime.command_lock:''')
change('    from rviz_goal_proposals import attach as attach_rviz_proposals','''    if os.getenv('AGV_ENABLE_STAGED_MISSIONS','0')=='1':
        from mission_api import attach as attach_missions
        attach_missions(app,runtime,require_auth,nav_goal,stop,GoalRequest)
    from rviz_goal_proposals import attach as attach_rviz_proposals''')
p.write_text(s)
