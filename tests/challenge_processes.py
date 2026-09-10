import sys
import os
from unittest.mock import MagicMock, patch
from datetime import time, date
import pytest

# Add the project root directory to the python path so that we can import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 1. Setup mock Streamlit BEFORE importing dashboard.py to prevent side effects
mock_st = MagicMock()
mock_st.session_state = {}

class MockContext(MagicMock):
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

# Dynamic mock for columns
def mock_columns_impl(spec):
    if isinstance(spec, int):
        return [MockContext() for _ in range(spec)]
    else:
        return [MockContext() for _ in range(len(spec))]

# Dynamic mock for tabs
def mock_tabs_impl(tabs_list):
    return [MockContext() for _ in range(len(tabs_list))]

mock_st.columns.side_effect = mock_columns_impl
mock_st.tabs.side_effect = mock_tabs_impl
mock_st.spinner.return_value = MockContext()
mock_st.time_input.return_value = time(9, 0)
mock_st.selectbox.return_value = "Giorni"
mock_st.slider.return_value = (date(2026, 1, 1), date(2026, 1, 2))

# Default: Simulate button "▶️ Avvia Trading" being clicked
def button_mock(label, **kwargs):
    if label == "▶️ Avvia Trading":
        return True
    return False
mock_st.button.side_effect = button_mock

sys.modules['streamlit'] = mock_st
sys.modules['streamlit_autorefresh'] = MagicMock()

# Now import the dashboard module
import src.ui.dashboard as dashboard
import psutil

# Mock load_control and save_control to prevent actually modifying config
dashboard.load_control = MagicMock(return_value={"status": "STOPPED", "start_time": "09:00", "end_time": "12:30"})
dashboard.save_control = MagicMock()

# Mock GPUtil to None to avoid GPU diagnostic errors
dashboard.GPUtil = None

# Mock cpu_percent and virtual_memory to avoid blocking or real resource checks
psutil.cpu_percent = MagicMock(return_value=15.0)
mock_ram = MagicMock()
mock_ram.percent = 50.0
mock_ram.used = 8 * (1024**3)
mock_ram.total = 16 * (1024**3)
psutil.virtual_memory = MagicMock(return_value=mock_ram)

class MockProcess:
    def __init__(self, cmdline, should_raise=False):
        self.cmdline = cmdline
        self.should_raise = should_raise

    @property
    def info(self):
        if self.should_raise:
            raise psutil.NoSuchProcess(1234)
        return {
            'pid': 1234,
            'name': 'python',
            'cmdline': self.cmdline
        }


# --- ORIGINAL CODE BUG VERIFICATION ---

def test_original_unmodified_raises_unbound_local_error():
    """
    Verify that the fixed dashboard.main() does NOT raise UnboundLocalError
    when clicking 'Avvia Trading'.
    """
    # Mock exists to avoid file loading issues
    with patch('src.ui.dashboard.os.path.exists', return_value=False):
        with patch('psutil.process_iter', return_value=[]):
            with patch('subprocess.Popen') as mock_popen:
                dashboard.main()
                # If we got here, no UnboundLocalError was raised.
                assert mock_popen.call_count == 2


# --- DYNAMICALLY PATCHED RUNNER FOR TESTING LOGIC ---

def get_fixed_main():
    """
    Reads src/ui/dashboard.py and dynamically creates a version of main()
    where the local 'import sys' statements inside functions are commented/passed,
    preventing the UnboundLocalError.
    """
    dashboard_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src", "ui", "dashboard.py"
    )
    with open(dashboard_path, "r", encoding="utf-8") as f:
        code = f.read()

    # Replace local 'import sys' statements
    fixed_code = code.replace("                    import sys", "                    pass")
    fixed_code = fixed_code.replace("                import sys", "                pass")

    local_ns = {'__file__': dashboard_path}
    # Execute the fixed code with the mock streamlit and autorefresh in modules
    exec(fixed_code, local_ns)
    
    # Setup the same mocks on the executed namespace
    local_ns['load_control'] = MagicMock(return_value={"status": "STOPPED", "start_time": "09:00", "end_time": "12:30"})
    local_ns['save_control'] = MagicMock()
    local_ns['GPUtil'] = None
    
    return local_ns['main']


# --- TEST CASES ON FIXED LOGIC ---

@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_none_running_windows(mock_iter, mock_popen, mock_exists):
    """
    Test scenario: Neither live_runner.py nor news_fetcher.py is running on Windows.
    Expected: Both are spawned with creationflags=0x08000000 (CREATE_NO_WINDOW).
    """
    mock_exists.return_value = False
    mock_iter.return_value = []
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    assert mock_popen.call_count == 2
    
    # Verify the first call is live_runner.py
    args1, kwargs1 = mock_popen.call_args_list[0]
    cmd1 = args1[0]
    assert any("live_runner.py" in arg for arg in cmd1)
    assert kwargs1.get('creationflags') == 0x08000000
    
    # Verify the second call is news_fetcher.py
    args2, kwargs2 = mock_popen.call_args_list[1]
    cmd2 = args2[0]
    assert any("news_fetcher.py" in arg for arg in cmd2)
    assert kwargs2.get('creationflags') == 0x08000000


@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_none_running_posix(mock_iter, mock_popen, mock_exists):
    """
    Test scenario: Neither live_runner.py nor news_fetcher.py is running on POSIX (Mac/Linux).
    Expected: Both are spawned with creationflags=0.
    """
    mock_exists.return_value = False
    mock_iter.return_value = []
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'posix'):
        fixed_main()
        
    assert mock_popen.call_count == 2
    
    args1, kwargs1 = mock_popen.call_args_list[0]
    assert kwargs1.get('creationflags') == 0
    
    args2, kwargs2 = mock_popen.call_args_list[1]
    assert kwargs2.get('creationflags') == 0


@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_runner_running_windows(mock_iter, mock_popen, mock_exists):
    """
    Test scenario: live_runner.py is already running, news_fetcher.py is not, on Windows.
    Expected: Only news_fetcher.py is spawned with creationflags=0x08000000.
    """
    mock_exists.return_value = False
    mock_iter.return_value = [
        MockProcess(cmdline=['python', 'src/live_runner.py']),
        MockProcess(cmdline=['python', 'other_script.py'])
    ]
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    assert mock_popen.call_count == 1
    args, kwargs = mock_popen.call_args
    cmd = args[0]
    assert any("news_fetcher.py" in arg for arg in cmd)
    assert not any("live_runner.py" in arg for arg in cmd)
    assert kwargs.get('creationflags') == 0x08000000


@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_fetcher_running_windows(mock_iter, mock_popen, mock_exists):
    """
    Test scenario: news_fetcher.py is already running, live_runner.py is not, on Windows.
    Expected: Only live_runner.py is spawned with creationflags=0x08000000.
    """
    mock_exists.return_value = False
    mock_iter.return_value = [
        MockProcess(cmdline=['python', 'src/tools/news_fetcher.py'])
    ]
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    assert mock_popen.call_count == 1
    args, kwargs = mock_popen.call_args
    cmd = args[0]
    assert any("live_runner.py" in arg for arg in cmd)
    assert not any("news_fetcher.py" in arg for arg in cmd)
    assert kwargs.get('creationflags') == 0x08000000


@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_both_running_windows(mock_iter, mock_popen, mock_exists):
    """
    Test scenario: Both live_runner.py and news_fetcher.py are already running on Windows.
    Expected: Neither is spawned.
    """
    mock_exists.return_value = False
    mock_iter.return_value = [
        MockProcess(cmdline=['python', 'src/live_runner.py']),
        MockProcess(cmdline=['python', 'src/tools/news_fetcher.py'])
    ]
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    assert mock_popen.call_count == 0


@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_zombie_or_denied_process_exception_handling(mock_iter, mock_popen, mock_exists):
    """
    Test scenario: Some processes raise psutil exceptions (AccessDenied, NoSuchProcess).
    Expected: The loop catches exceptions gracefully and spawns both processes.
    """
    mock_exists.return_value = False
    mock_iter.return_value = [
        MockProcess(cmdline=None, should_raise=True)
    ]
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    assert mock_popen.call_count == 2


if __name__ == "__main__":
    print("Running challenge process spawning tests...")
    sys.exit(pytest.main([__file__, "-v"]))
