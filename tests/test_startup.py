import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest
import matplotlib

# This is needed to prevent matplotlib from trying to use the X server
matplotlib.use('Agg')


@pytest.fixture
def mock_all_ophyd_devices():
    """
    Mock EpicsSignalBase methods to prevent any EPICS connections.
    All signals return 0 for reads and do nothing for writes.
    """
    import ophyd

    @classmethod
    def cls_noop(cls, *args, **kwargs):
        return
    
    def noop(self, *args, **kwargs):
        return
    
    def mock_get(self, *args, **kwargs):
        return 7
    
    def mock_subscribe(self, *args, **kwargs):
        return 0

    # Save originals
    originals = {
        'Device.wait_for_connection': ophyd.Device.wait_for_connection,
        'Device.connected': ophyd.Device.connected,
        'EpicsSignal.wait_for_connection': ophyd.signal.EpicsSignal.wait_for_connection,
        'EpicsSignalBase.wait_for_connection': ophyd.signal.EpicsSignalBase.wait_for_connection,
        'EpicsSignalBase.get': ophyd.signal.EpicsSignalBase.get,
        'EpicsSignalBase.put': ophyd.signal.EpicsSignalBase.put,
        'EpicsSignalBase.subscribe': ophyd.signal.EpicsSignalBase.subscribe,
        'EpicsSignalBase.set': ophyd.signal.EpicsSignalBase.set,
        'EpicsSignalBase.set_defaults': ophyd.signal.EpicsSignalBase.set_defaults,
        'PVPositioner.position': ophyd.PVPositioner.position,
        'EpicsMotor.position': ophyd.EpicsMotor.position,
    }

    # Apply mocks
    ophyd.Device.wait_for_connection = noop
    ophyd.Device.connected = property(lambda self: True)
    ophyd.signal.EpicsSignal.wait_for_connection = noop
    ophyd.signal.EpicsSignalBase.wait_for_connection = noop
    ophyd.signal.EpicsSignalBase.get = mock_get
    ophyd.signal.EpicsSignalBase.put = noop
    ophyd.signal.EpicsSignalBase.subscribe = mock_subscribe
    ophyd.signal.EpicsSignalBase.set = noop
    ophyd.signal.EpicsSignalBase.set_defaults = cls_noop
    
    # Mock position property to return a safe default for disconnected motors
    ophyd.PVPositioner.position = property(lambda self: 0.0)
    ophyd.EpicsMotor.position = property(lambda self: 0.0)
    
    # Mock PseudoPositioner real_position to return proper values
    def mock_real_position(self):
        # Return a namedtuple with all real positioners set to 0.0
        if hasattr(self, 'RealPosition'):
            fields = self.RealPosition._fields
            return self.RealPosition(**{field: 0.0 for field in fields})
        return None
    
    originals['PseudoPositioner.real_position'] = ophyd.PseudoPositioner.real_position
    ophyd.PseudoPositioner.real_position = property(mock_real_position)
    
    yield
    
    # Restore originals
    ophyd.Device.wait_for_connection = originals['Device.wait_for_connection']
    ophyd.Device.connected = originals['Device.connected']
    ophyd.signal.EpicsSignal.wait_for_connection = originals['EpicsSignal.wait_for_connection']
    ophyd.signal.EpicsSignalBase.wait_for_connection = originals['EpicsSignalBase.wait_for_connection']
    ophyd.signal.EpicsSignalBase.get = originals['EpicsSignalBase.get']
    ophyd.signal.EpicsSignalBase.put = originals['EpicsSignalBase.put']
    ophyd.signal.EpicsSignalBase.subscribe = originals['EpicsSignalBase.subscribe']
    ophyd.signal.EpicsSignalBase.set = originals['EpicsSignalBase.set']
    ophyd.signal.EpicsSignalBase.set_defaults = originals['EpicsSignalBase.set_defaults']
    ophyd.PVPositioner.position = originals['PVPositioner.position']
    ophyd.EpicsMotor.position = originals['EpicsMotor.position']
    if 'PseudoPositioner.real_position' in originals:
        ophyd.PseudoPositioner.real_position = originals['PseudoPositioner.real_position']


@pytest.fixture
def mock_services():
    import json
    import pandas as pd
    
    # Create a mock DataFrame for the attenuator database
    # The structure should have energy-specific material keys
    # Each material contains a dict of attenuator positions with their thicknesses
    mock_att_data = {
        'Nb_9.7keV': {
            'att0': 0.0,
            'att1': 25.0,
            'att2': 50.0,
            'att3': 75.0,
            'att4': 100.0,
        },
        'Si_14.4keV': {
            'att0': 0.0,
            'att1': 25.0,
            'att2': 50.0,
            'att3': 75.0,
            'att4': 100.0,
        },
        'Cu_16.1keV': {
            'att0': 0.0,
            'att1': 25.0,
            'att2': 50.0,
            'att3': 75.0,
            'att4': 100.0,
        },
        'Al_23keV': {
            'att0': 0.0,
            'att1': 25.0,
            'att2': 50.0,
            'att3': 75.0,
            'att4': 100.0,
        },
    }
    mock_df = pd.DataFrame({
        'date': ['2024-01-01'],
        'attenuators': [json.dumps(mock_att_data)]
    })
    
    original_read_csv = pd.read_csv
    
    def mock_read_csv(filepath, *args, **kwargs):
        # Mock the attenuator database file
        if 'opls_attenuators_database.csv' in str(filepath):
            return mock_df
        # For other files, use the original function
        return original_read_csv(filepath, *args, **kwargs)
    
    with patch("redis.Redis", return_value=MagicMock()), \
         patch("tiled.client.from_profile", return_value=MagicMock()), \
         patch("tiled.client.from_uri", return_value=MagicMock()), \
         patch("pyOlog.SimpleOlogClient", return_value=MagicMock()), \
         patch("pandas.read_csv", side_effect=mock_read_csv):
        os.environ["TILED_BLUESKY_WRITING_API_KEY_OPLS"] = "mocked_api_key"
        yield
    del os.environ["TILED_BLUESKY_WRITING_API_KEY_OPLS"]

@pytest.fixture
def mock_nslsii():
    def mock_configure_base(ipython_user_ns, beamline_name=None, **kwargs):
        from bluesky.callbacks.best_effort import BestEffortCallback
        ipython_user_ns["RE"] = MagicMock()
        ipython_user_ns["sd"] = MagicMock()
        ipython_user_ns["db"] = MagicMock()
        ipython_user_ns["bec"] = BestEffortCallback()
        

    def mock_configure_kafka_publisher(run_engine, beamline_name=None, **kwargs):
        ...

    with patch("nslsii.configure_base", side_effect=mock_configure_base), \
         patch("nslsii.configure_kafka_publisher", side_effect=mock_configure_kafka_publisher):
        yield


@pytest.fixture
def startup_dir():
    profile_dir = Path(__file__).parent.parent
    startup_dir = profile_dir / "startup"
    sys.path.insert(0, str(startup_dir))
    yield startup_dir
    sys.path.remove(str(startup_dir))


@pytest.fixture
def startup_shell(mock_all_ophyd_devices, mock_services, mock_nslsii, startup_dir):
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.core.profiledir import ProfileDir
    
    # Use the project directory as the profile directory (like --profile-dir=.)
    project_dir = startup_dir.parent
    profile_dir = ProfileDir(location=str(project_dir))
    
    shell = InteractiveShell.instance(profile_dir=profile_dir)
    
    try:
        with patch("builtins.input", return_value="ISR"):
            for file in sorted(startup_dir.glob("*.py")):
                print(f"Running {file}")
                # Set __file__ in the shell namespace so startup scripts can use it
                shell.user_ns['__file__'] = str(file)
                with open(file, "r") as f:
                    code = f.read()
                result = shell.run_cell(code, store_history=True, silent=True)
                result.raise_error()
            globals().update(shell.user_ns)
            yield shell
    finally:
        InteractiveShell.clear_instance()


def test_startup_namespace(startup_shell):
    assert "RE" in globals(), "RunEngine not found"
    assert "bec" in globals(), "BestEffortCallback not found"