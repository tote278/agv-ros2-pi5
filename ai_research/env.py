"""Gymnasium differential drive. SIMULATION ONLY; assumed sonar geometry, no ROS."""
import math
import gymnasium as gym
from gymnasium import spaces
import numpy as np

WHEEL_RADIUS = 0.034
WHEEL_SEPARATION = 0.218
HALF_X, HALF_Y = 0.07, 0.13
DT = 0.2
BEAMS = 72
SENSOR_MAX = 4.0


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


class TotetEnv(gym.Env):
    metadata = {'render_modes': []}

    def __init__(self, max_steps=450):
        super().__init__()
        self.action_space = spaces.Box(-1.0, 1.0, (2,), dtype=np.float32)
        self.observation_space = spaces.Box(-1.0, 1.0, (BEAMS+8,), dtype=np.float32)
        self.max_steps = max_steps
        self.angles = np.linspace(-math.pi, math.pi, BEAMS, endpoint=False)
        self.pose = np.zeros(3)
        self.goal = np.zeros(2)
        self.obstacles = []  # circles: x,y,radius,low (not seen by simulated LiDAR)
        self.last_action = np.zeros(2)
        self.bounds = np.array([-1.2, 1.2, -1.0, 1.0])
        self.steps = 0
        self.path_length = 0.
        self.rotation = 0.
        self.spin_steps = 0
        self.done = False

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.scene = self.np_random.choice(['open', 'corridor', 'clutter'])
        self.pose = np.array([-.75, self.np_random.uniform(-.2,.2), self.np_random.uniform(-.3,.3)])
        self.goal = np.array([self.np_random.uniform(.35,.8), self.np_random.uniform(-.2,.2)])
        self.obstacles = []
        if self.scene == 'corridor':
            for x in np.linspace(-.7,.75,5):
                self.obstacles.extend([(x,.6,.15,False),(x,-.6,.15,False)])
        elif self.scene == 'clutter':
            self.obstacles = [(self.np_random.uniform(-.1,.15), self.np_random.uniform(-.17,.17),
                               self.np_random.uniform(.08,.14),False),
                              (.4,self.np_random.choice([-.6,.6]),.12,True)]
        if options and options.get('scene') == 'open':
            self.scene, self.obstacles = 'open', []
        self.steps = 0
        self.path_length = self.rotation = 0.
        self.spin_steps = 0
        self.done = False
        self.last_action = np.zeros(2)
        self.previous_distance = np.linalg.norm(self.goal-self.pose[:2])
        return self._obs(), self._info(False,False)

    def collision(self, pose=None):
        x,y,yaw = self.pose if pose is None else pose
        c,s = math.cos(yaw), math.sin(yaw)
        # Exact oriented rectangular chassis against circle obstacles and axis-aligned walls.
        corners = np.array([[xx,yy] for xx in [-HALF_X,HALF_X] for yy in [-HALF_Y,HALF_Y]])
        rotated = corners @ np.array([[c,s],[-s,c]]) + [x,y]
        if ((rotated[:,0] <= self.bounds[0]).any() or (rotated[:,0] >= self.bounds[1]).any()
                or (rotated[:,1] <= self.bounds[2]).any() or (rotated[:,1] >= self.bounds[3]).any()):
            return True
        for ox,oy,r,_ in self.obstacles:
            dx,dy = ox-x,oy-y
            local = np.array([c*dx+s*dy, -s*dx+c*dy])
            closest = np.clip(local, [-HALF_X,-HALF_Y], [HALF_X,HALF_Y])
            if np.linalg.norm(local-closest) <= r:
                return True
        return False

    def rays(self, angles, origin=None, see_low=False):
        origin = self.pose[:2] if origin is None else np.asarray(origin)
        dirs = np.stack([np.cos(angles+self.pose[2]), np.sin(angles+self.pose[2])],axis=1)
        result = np.full(len(angles), SENSOR_MAX)
        for axis, lo, hi in [(0,self.bounds[0],self.bounds[1]),(1,self.bounds[2],self.bounds[3])]:
            with np.errstate(divide='ignore', invalid='ignore'):
                for boundary in (lo,hi):
                    t = (boundary-origin[axis])/dirs[:,axis]
                    result = np.minimum(result,np.where(t>0,t,SENSOR_MAX))
        for x,y,r,low in self.obstacles:
            if low and not see_low:
                continue
            rel = np.array([x,y])-origin
            proj = dirs@rel
            discriminant = r*r-(rel@rel-proj*proj)
            t = proj-np.sqrt(np.maximum(discriminant,0))
            result = np.minimum(result,np.where((discriminant>=0)&(t>0),t,SENSOR_MAX))
        return np.clip(result,0,SENSOR_MAX)

    def sonar(self):
        # Assumed mounts/FOV for simulation only, NOT actual robot calibration.
        c,s = math.cos(self.pose[2]),math.sin(self.pose[2])
        origin = self.pose[:2]+HALF_X*np.array([c,s])
        return np.array([self.rays(a+np.linspace(-.15,.15,5),origin,True).min()
                         for a in [.65,0.,-.65]])

    def _obs(self):
        offset = self.goal-self.pose[:2]
        heading = wrap(math.atan2(offset[1],offset[0])-self.pose[2])
        return np.concatenate([self.rays(self.angles)/SENSOR_MAX,self.sonar()/SENSOR_MAX,
            [min(np.linalg.norm(offset)/3,1),math.cos(heading),math.sin(heading)],
            self.last_action]).astype(np.float32)

    def _info(self, collision, success):
        return {'source': 'SIMULATION', 'scene': getattr(self,'scene','uninitialized'),
                'collision': bool(collision), 'success': bool(success),
                'path_length_m': float(self.path_length), 'rotation_rad': float(self.rotation),
                'spin_steps': self.spin_steps, 'steps': self.steps,
                'distance_to_goal_m': float(np.linalg.norm(self.goal-self.pose[:2])),
                'pose':self.pose.tolist(),'goal':self.goal.tolist(),
                'obstacles':[[float(x),float(y),float(r),bool(low)] for x,y,r,low in self.obstacles],
                'bounds':self.bounds.tolist()}

    def step(self, action):
        if self.done:
            raise RuntimeError('Episode ended; reset before next step')
        raw = np.asarray(action, float)
        if raw.shape != (2,) or not np.isfinite(raw).all():
            raise ValueError('Action must be finite [linear,angular]')
        a = np.clip(raw,-1,1)
        v = float(a[0]*(.10 if a[0]>=0 else .08))
        w = float(a[1]*.30)
        left = (v-w*WHEEL_SEPARATION/2)/WHEEL_RADIUS
        right = (v+w*WHEEL_SEPARATION/2)/WHEEL_RADIUS
        # Derive actual body twist from wheel angular velocity, no fictitious ROS commands.
        v = WHEEL_RADIUS*(left+right)/2
        w = WHEEL_RADIUS*(right-left)/WHEEL_SEPARATION
        collision = self.collision()
        for _ in range(4):
            candidate = self.pose.copy()
            candidate[:2] += v*np.array([math.cos(self.pose[2]),math.sin(self.pose[2])])*DT/4
            candidate[2] = wrap(candidate[2]+w*DT/4)
            if self.collision(candidate):
                collision = True
                break
            self.path_length += abs(v)*DT/4
            self.rotation += abs(w)*DT/4
            self.pose = candidate
        distance = float(np.linalg.norm(self.goal-self.pose[:2]))
        success = distance < .10 and not collision
        self.spin_steps += int(abs(v)<.01 and abs(w)>.06)
        self.steps += 1
        reward = (self.previous_distance-distance)*40-.015-abs(w)*.03
        reward -= np.linalg.norm(a-self.last_action)*.015
        if abs(v)<.01 and abs(w)>.06:
            reward -= .03
        if self.sonar().min()<.20:
            reward -= .05
        reward += 25 if success else -30 if collision else 0
        self.previous_distance = distance
        self.last_action = a.copy()
        terminated = success or collision
        truncated = self.steps>=self.max_steps and not terminated
        self.done = terminated or truncated
        info = self._info(collision,success)
        info['linear_mps'],info['angular_radps'] = v,w
        return self._obs(),float(reward),terminated,truncated,info


def reactive_baseline(env):
    """Conventional goal attraction + obstacle repulsion, NOT production Nav2."""
    obs = env._obs()
    heading = math.atan2(obs[BEAMS+5],obs[BEAMS+4])
    scan = obs[:BEAMS]*SENSOR_MAX
    close = scan<.45
    repulsion = -np.sum(np.sin(env.angles[close])*(.45-scan[close]))*.6
    turn = np.clip((heading+repulsion)*2,-1,1)
    forward = np.min(scan[np.abs(env.angles)<.35])
    v = max(0,math.cos(heading))*np.clip((forward-.18)/.35,0,1)
    if env.sonar().min()<.12:
        v = 0.
    return np.array([v,turn],np.float32)
