import sys
import os
from unittest.mock import MagicMock, patch
import pytest
import psutil

# Add the project root directory to the python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import the get_fixed_main function logic to get the main function for dashboard
from tests.challenge_processes import get_fixed_main, MockProcess

@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_false_positive_similar_suffix_live_runner(mock_iter, mock_popen, mock_exists):
    """
    Challenge/Stress Test: A process containing the suffix 'live_runner.py' is running (e.g. 'not_live_runner.py').
    Result: The dashboard incorrectly matches this as the active 'live_runner.py' and does not start the real runner.
    """
    mock_exists.return_value = False
    mock_iter.return_value = [
        MockProcess(cmdline=['python', 'src/not_live_runner.py'])
    ]
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    # Crucial finding: mock_popen is NOT called for live_runner.py because
    # 'not_live_runner.py' matches arg.endswith("live_runner.py").
    # This proves a false positive blocking bug where another process blocks starting the real live runner!
    # Expected call count for popen is 1 (only news_fetcher.py is started)
    assert mock_popen.call_count == 1
    args, kwargs = mock_popen.call_args
    cmd = args[0]
    assert any("news_fetcher.py" in arg for arg in cmd)
    assert not any("live_runner.py" in arg for arg in cmd)

@patch('src.ui.dashboard.os.path.exists')
@patch('subprocess.Popen')
@patch('psutil.process_iter')
def test_false_positive_similar_suffix_news_fetcher(mock_iter, mock_popen, mock_exists):
    """
    Challenge/Stress Test: A process containing the suffix 'news_fetcher.py' is running (e.g. 'fake_news_fetcher.py').
    Result: The dashboard incorrectly matches this as the active 'news_fetcher.py' and does not start it.
    """
    mock_exists.return_value = False
    mock_iter.return_value = [
        MockProcess(cmdline=['python', 'src/tools/fake_news_fetcher.py'])
    ]
    
    fixed_main = get_fixed_main()
    with patch('src.ui.dashboard.os.name', 'nt'):
        fixed_main()
        
    # Only live_runner.py should be spawned
    assert mock_popen.call_count == 1
    args, kwargs = mock_popen.call_args
    cmd = args[0]
    assert any("live_runner.py" in arg for arg in cmd)
    assert not any("news_fetcher.py" in arg for arg in cmd)
