"""Local browser fixture; completely ROS-free, opt-in module invocation only."""
import uvicorn
from mobile_app.encoder_diag_backend.server import create_app
from mobile_app.encoder_diag_backend.tests.mock_adapter import MockAdapter

if __name__ == '__main__':
    adapter = MockAdapter(threaded=True)
    adapter.simulate_motion = True
    adapter.watchdog_simulation = True
    uvicorn.run(create_app(adapter, '/tmp/tote-encoder-diag-mock-logs'), host='127.0.0.1', port=18770)
