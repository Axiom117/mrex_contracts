function run_frame_tests(repo_root)
%RUN_FRAME_TESTS Headless round-trip and cross-language parity checks.
%
%   matlab -batch "addpath('matlab'); addpath('matlab/tests'); run_frame_tests(pwd)"
%
%   Verifies, for every frame in the L0 contract:
%     1. pack() emits exactly 64 bytes;
%     2. unpack(pack(x)) reproduces x;
%     3. the bytes produced by Python (tests/fixtures/*.golden.hex) decode to the
%        same field values, and re-packing reproduces those bytes exactly.

if nargin < 1
    repo_root = pwd;
end
fixtures = fullfile(repo_root, 'tests', 'fixtures');

fprintf('== frame round trips ==\n');
roundtrip_pose6d();
roundtrip_tool_state();
roundtrip_manipulator_state();
roundtrip_trajectory_point();

fprintf('== golden parity with Python ==\n');
golden_pose6d(fixtures);
golden_tool_state(fixtures);
golden_manipulator_state(fixtures);
golden_trajectory_point(fixtures);

fprintf('ALL MATLAB FRAME TESTS PASSED\n');
end

% ---------------------------------------------------------------- round trips

function roundtrip_pose6d()
p = mrex.contracts.Pose6D();
assert_equal(p.toStruct(), mrex.contracts.Pose6D.unpack(p.pack()).toStruct(), 'Pose6D default');

p = mrex.contracts.Pose6D();
p.timestamp_ns = uint64(1234567890123456);
p.xyz = [1.5 -2.25 3.75];
p.quat_xyzw = single([0 0 0.7071068 0.7071068]);
p.seq = uint32(42);
p.reproj_error_px = single(0.125);
p.body_id = uint16(7);
p.flags = uint16(3);
bytes = p.pack();
assert(numel(bytes) == 64, 'Pose6D must pack to 64 bytes, got %d', numel(bytes));
assert_equal(p.toStruct(), mrex.contracts.Pose6D.unpack(bytes).toStruct(), 'Pose6D populated');
end

function roundtrip_tool_state()
t = mrex.contracts.ToolState();
assert_equal(t.toStruct(), mrex.contracts.ToolState.unpack(t.pack()).toStruct(), 'ToolState default');

t.tip_xyz = [10 -20 30.5];
t.axis_vec = [0 0 -1];
t.seq = uint32(9);
t.tool_id = uint8(2);
t.flags = uint8(1);
t.confidence_q16 = uint16(49151);
bytes = t.pack();
assert(numel(bytes) == 64, 'ToolState must pack to 64 bytes, got %d', numel(bytes));
assert_equal(t.toStruct(), mrex.contracts.ToolState.unpack(bytes).toStruct(), 'ToolState populated');
end

function roundtrip_manipulator_state()
m = mrex.contracts.ManipulatorState();
assert_equal(m.toStruct(), mrex.contracts.ManipulatorState.unpack(m.pack()).toStruct(), 'ManipulatorState default');

m.joint_positions = [1 2 3 4 5 6];
m.seq = uint32(77);
m.device_id = uint16(1);
m.state_flags = uint16(3);
bytes = m.pack();
assert(numel(bytes) == 64, 'ManipulatorState must pack to 64 bytes, got %d', numel(bytes));
assert_equal(m.toStruct(), mrex.contracts.ManipulatorState.unpack(bytes).toStruct(), 'ManipulatorState populated');
end

function roundtrip_trajectory_point()
tp = mrex.contracts.TrajectoryPoint();
assert_equal(tp.toStruct(), mrex.contracts.TrajectoryPoint.unpack(tp.pack()).toStruct(), 'TrajectoryPoint default');

tp.point_id = uint32(9001);
tp.mode = uint8(1);
tp.override_flag = true;
tp.feedforward_dt_ms = single(5);
tp.target_values = [100 -20.5 3 0 0 1.5707964];
bytes = tp.pack();
assert(numel(bytes) == 64, 'TrajectoryPoint must pack to 64 bytes, got %d', numel(bytes));
assert_equal(tp.toStruct(), mrex.contracts.TrajectoryPoint.unpack(bytes).toStruct(), 'TrajectoryPoint populated');
end

% ------------------------------------------------------------ golden fixtures

function golden_pose6d(fixtures)
raw = read_hex(fullfile(fixtures, 'pose6d.golden.hex'));
e = jsondecode(fileread(fullfile(fixtures, 'pose6d.golden.json')));

p = mrex.contracts.Pose6D.unpack(raw);
tol = 1e-6;
assert(double(p.timestamp_ns) == e.timestamp_ns, 'Pose6D timestamp_ns mismatch');
assert(max(abs(p.xyz - e.xyz(:).')) <= tol, 'Pose6D xyz mismatch');
assert(max(abs(double(p.quat_xyzw) - e.quat_xyzw(:).')) <= tol, 'Pose6D quat mismatch');
assert(double(p.seq) == e.seq, 'Pose6D seq mismatch');
assert(abs(double(p.reproj_error_px) - e.reproj_error_px) <= tol, 'Pose6D reproj mismatch');
assert(double(p.body_id) == e.body_id, 'Pose6D body_id mismatch');
assert(double(p.flags) == e.flags, 'Pose6D flags mismatch');
assert(isequal(p.pack(), raw), 'Pose6D must re-pack to the exact Python bytes');
end

function golden_tool_state(fixtures)
raw = read_hex(fullfile(fixtures, 'tool_state.golden.hex'));
e = jsondecode(fileread(fullfile(fixtures, 'tool_state.golden.json')));

t = mrex.contracts.ToolState.unpack(raw);
tol = 1e-6;
assert(double(t.timestamp_ns) == e.timestamp_ns, 'ToolState timestamp_ns mismatch');
assert(max(abs(t.tip_xyz - e.tip_xyz(:).')) <= tol, 'ToolState tip_xyz mismatch');
assert(max(abs(t.axis_vec - e.axis_vec(:).')) <= tol, 'ToolState axis_vec mismatch');
assert(double(t.seq) == e.seq, 'ToolState seq mismatch');
assert(double(t.tool_id) == e.tool_id, 'ToolState tool_id mismatch');
assert(double(t.flags) == e.flags, 'ToolState flags mismatch');
assert(double(t.confidence_q16) == e.confidence_q16, 'ToolState confidence mismatch');
assert(isequal(t.pack(), raw), 'ToolState must re-pack to the exact Python bytes');
end

function golden_manipulator_state(fixtures)
raw = read_hex(fullfile(fixtures, 'manipulator_state.golden.hex'));
e = jsondecode(fileread(fullfile(fixtures, 'manipulator_state.golden.json')));

m = mrex.contracts.ManipulatorState.unpack(raw);
tol = 1e-6;
assert(double(m.timestamp_ns) == e.timestamp_ns, 'ManipulatorState timestamp_ns mismatch');
assert(max(abs(m.joint_positions - e.joint_positions(:).')) <= tol, 'ManipulatorState joints mismatch');
assert(double(m.seq) == e.seq, 'ManipulatorState seq mismatch');
assert(double(m.device_id) == e.device_id, 'ManipulatorState device_id mismatch');
assert(double(m.state_flags) == e.state_flags, 'ManipulatorState state_flags mismatch');
assert(isequal(m.pack(), raw), 'ManipulatorState must re-pack to the exact Python bytes');
end

function golden_trajectory_point(fixtures)
raw = read_hex(fullfile(fixtures, 'trajectory_point.golden.hex'));
e = jsondecode(fileread(fullfile(fixtures, 'trajectory_point.golden.json')));

tp = mrex.contracts.TrajectoryPoint.unpack(raw);
tol = 1e-6;
assert(double(tp.point_id) == e.point_id, 'TrajectoryPoint point_id mismatch');
assert(double(tp.mode) == e.mode, 'TrajectoryPoint mode mismatch');
assert(tp.override_flag == logical(e.override_flag), 'TrajectoryPoint override mismatch');
assert(abs(double(tp.feedforward_dt_ms) - e.feedforward_dt_ms) <= tol, 'TrajectoryPoint dt mismatch');
assert(max(abs(tp.target_values - e.target_values(:).')) <= tol, 'TrajectoryPoint targets mismatch');
assert(isequal(tp.pack(), raw), 'TrajectoryPoint must re-pack to the exact Python bytes');
end

% ------------------------------------------------------------------- helpers

function raw = read_hex(path)
hex = strtrim(fileread(path));
raw = uint8(sscanf(hex, '%2x')).';
assert(numel(raw) == 64, '%s must describe 64 bytes, got %d', path, numel(raw));
end

function assert_equal(actual, expected, label)
if ~isequal(actual, expected)
    error('mrex:contracts:roundtripFailed', '%s did not survive pack/unpack', label);
end
end
