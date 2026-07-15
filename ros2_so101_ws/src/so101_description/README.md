# SO-101 RViz Description

This package wraps the SO-101 6DOF URDF from:

https://github.com/TheRobotStudio/SO-ARM100/blob/main/Simulation/SO101/so101_new_calib.urdf

The URDF mesh paths were converted from relative `assets/...` paths to
`package://so101_description/assets/...` so RViz can load the STL files.

## Build

Run these commands inside a ROS2 environment:

```bash
cd ~/Documents/lerobot/ros2_so101_ws
colcon build --symlink-install
source install/setup.bash
```

On Windows PowerShell with a native ROS2 install, use:

```powershell
cd $env:USERPROFILE\Documents\lerobot\ros2_so101_ws
colcon build --symlink-install
.\install\setup.ps1
```

## View With Joint Sliders

```bash
ros2 launch so101_description display.launch.py
```

## ESP32 Six-Pot Leader: RViz Dry Run And SO-101 Control

The matching firmware and Windows bridge are:

- `scripts_local/esp32_wh148_leader_arm.ino`
- `scripts_local/esp32_wh148_leader_bridge.py`

Wire each potentiometer's two outer legs to ESP32 **3V3** and **GND**, and its
center/wiper leg to the GPIO below. Do not apply 5 V to an ESP32 ADC input.

| GPIO | SO-101 joint |
| ---: | --- |
| 32 | `shoulder_pan` |
| 33 | `shoulder_lift` |
| 34 | `elbow_flex` |
| 35 | `wrist_flex` |
| 25 | `wrist_roll` |
| 26 | `gripper` |

Upload the `.ino` sketch as an **ESP32 Dev Module** at 115200 baud. Close the
Arduino Serial Monitor afterward because only one program can own the COM port.

Start the dedicated receiver and RViz from a ROS 2 shell (WSL example):

```bash
cd /mnt/c/Users/herma/Documents/lerobot/ros2_so101_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select so101_description
source install/setup.bash
ros2 launch so101_description esp32_pot_leader.launch.py
```

In Windows PowerShell, find the ESP32 port:

```powershell
cd $env:USERPROFILE\Documents\lerobot
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py --list-ports
```

For the first dry run, learn all six potentiometer ranges and save them:

```powershell
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py `
  --leader-port COM7 --dry-run --rviz --control-mode absolute --recalibrate
```

During the 10-second calibration window, move every leader joint through its
full safe mechanical range several times. Then press `e` in PowerShell to arm
the RViz stream. In absolute mode, each learned ADC minimum/maximum maps to the
corresponding lower/upper SO-101 URDF joint limit; values outside the learned
range are clamped. Calibration is reused from
`config/wh148_leader_pot_calibration.json` on later runs.

To redo only one or more joints while preserving every other saved range, use
`--recalibrate-only`. This also saves the supplied inversion list:

```powershell
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py `
  --leader-port COM7 --dry-run --rviz --control-mode absolute `
  --recalibrate-only gripper --autocalib-seconds 15 `
  --invert shoulder_pan,shoulder_lift
```

Move only the gripper during that calibration window. Later runs can omit
`--invert`; the bridge reloads `shoulder_pan` and `shoulder_lift` from
`inverted_motors` in the saved calibration file.

If a joint moves backward, quit with `q` and add it to `--invert`, for example:

```powershell
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py `
  --leader-port COM7 --dry-run --rviz --control-mode absolute `
  --invert shoulder_lift,elbow_flex
```

Only after the entire motion looks correct in RViz, connect the calibrated real
SO-101. Start with relative mode so enabling control captures the current poses
as matched centers:

```powershell
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py `
  --leader-port COM7 --robot-port COM6 --rviz --control-mode relative `
  --max-relative-target 2
```

Absolute mode can later use the follower's own LeRobot calibration limits:

```powershell
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py `
  --leader-port COM7 --robot-port COM6 --rviz --control-mode absolute `
  --max-relative-target 2
```

After verifying directions and clearances, use the faster bounded preset. It
streams targets at 50 Hz and keeps each servo goal at most 8 motor units ahead
of its measured position:

```powershell
uv run --extra feetech python .\scripts_local\esp32_wh148_leader_bridge.py `
  --leader-port COM7 --robot-port COM6 --rviz --control-mode absolute `
  --max-enable-error 0 --fast-control
```

Explicit `--max-rate` or `--max-relative-target` values override the fast
preset. Avoid large tracking horizons until the arm follows freely at 8.

For real-arm absolute mode, the bridge refuses to enable if any target is more
than 10 motor units from the present pose (`--max-enable-error`). This prevents
an accidental jump when the leader and follower start in different poses.

The bridge always starts paused. Clear the workspace and align the leader to
the displayed/real pose before pressing `e`. Press `t` for immediate torque-off
or `q` to quit. Keep the robot power switch within reach; software limits are
not a substitute for a physical stop.

## Forward RViz Slider Targets To The Windows LeRobot Bridge

Start the Windows bridge first:

```powershell
cd $env:USERPROFILE\Documents\lerobot
.\activate_lerobot.ps1
python .\scripts_local\rviz_udp_lerobot_bridge.py --port COM6
```

Then launch RViz and the UDP publisher in WSL:

```bash
ros2 launch so101_description rviz_udp_control.launch.py
```

The Windows bridge starts paused. Press `e` in the PowerShell bridge window to
enable command streaming after the arm is clear.

## Display The Real Robot State In RViz

Start the WSL/RViz receiver:

```bash
cd ~/ros2_so101_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch so101_description display_real_state.launch.py
```

Start the Windows real-state publisher:

```powershell
cd $env:USERPROFILE\Documents\lerobot
.\activate_lerobot.ps1
python .\scripts_local\publish_lerobot_state_udp.py --port COM6
```

This is display-only. It reads the real servo positions and publishes them to
RViz; it does not command the servos.

## Play A Saved Manual Recording In RViz

```bash
ros2 launch so101_description play_recording.launch.py recording:=/absolute/path/to/recording.json
```

The recording JSON files created by `manual_record_replay_so101.py` are saved in:

```text
C:\Users\herma\Documents\lerobot\recordings
```
