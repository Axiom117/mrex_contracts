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
roundtrip_target_state();
roundtrip_target_batch();

fprintf('== golden parity with Python ==\n');
golden_pose6d(fixtures);
golden_tool_state(fixtures);
golden_manipulator_state(fixtures);
golden_target_state(fixtures);
golden_target_batch(fixtures);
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

function roundtrip_target_state()
t = mrex.contracts.TargetState();
assert_equal(t.toStruct(), mrex.contracts.TargetState.unpack(t.pack()).toStruct(), 'TargetState default');

t.timestamp_ns = uint64(1234567890123456);
t.xyz = [1.25 -2.5 0.75];
t.quat_xyzw = single([0 0 0.3826834 0.9238795]);
t.length_mm = single(0.85);
t.width_mm = single(0.55);
t.confidence = single(0.94);
t.instance_id = uint16(12);
t.class_id = uint8(1);
t.flags = uint8(3);
bytes = t.pack();
assert(numel(bytes) == 64, 'TargetState must pack to 64 bytes, got %d', numel(bytes));
assert_equal(t.toStruct(), mrex.contracts.TargetState.unpack(bytes).toStruct(), 'TargetState populated');
end

function roundtrip_target_batch()
b = mrex.contracts.TargetBatch();
bytes = b.pack();
assert(numel(bytes) == 4096, 'empty TargetBatch must pack to 4096 bytes, got %d', numel(bytes));
assert(double(b.valid_count) == 0, 'empty TargetBatch must report valid_count 0');
assert(numel(mrex.contracts.TargetBatch.unpack(bytes).items) == 0, 'empty TargetBatch round trip');

b.frame_seq = uint64(99);
b.timestamp_ns = uint64(1234567890123456);
b.camera_id = uint16(2);
items = mrex.contracts.TargetState.empty(1, 0);
items(1).instance_id = uint16(1);
items(2).instance_id = uint16(2);
items(2).flags = uint8(1);
b.items = items;

bytes = b.pack();
assert(numel(bytes) == 4096, 'TargetBatch must pack to 4096 bytes, got %d', numel(bytes));
assert(double(b.valid_count) == 2, 'TargetBatch valid_count must derive from items');

back = mrex.contracts.TargetBatch.unpack(bytes);
assert_equal(b.toStruct(), back.toStruct(), 'TargetBatch populated');
end

function golden_target_state(fixtures)
raw = read_hex(fullfile(fixtures, 'target_state.golden.hex'), 64);
e = jsondecode(fileread(fullfile(fixtures, 'target_state.golden.json')));

t = mrex.contracts.TargetState.unpack(raw);
tol = 1e-6;
assert(double(t.timestamp_ns) == e.timestamp_ns, 'TargetState timestamp_ns mismatch');
assert(max(abs(t.xyz - e.xyz(:).')) <= tol, 'TargetState xyz mismatch');
assert(max(abs(double(t.quat_xyzw) - e.quat_xyzw(:).')) <= tol, 'TargetState quat mismatch');
assert(abs(double(t.length_mm) - e.length_mm) <= tol, 'TargetState length_mm mismatch');
assert(abs(double(t.width_mm) - e.width_mm) <= tol, 'TargetState width_mm mismatch');
assert(abs(double(t.confidence) - e.confidence) <= tol, 'TargetState confidence mismatch');
assert(double(t.instance_id) == e.instance_id, 'TargetState instance_id mismatch');
assert(double(t.class_id) == e.class_id, 'TargetState class_id mismatch');
assert(double(t.flags) == e.flags, 'TargetState flags mismatch');
assert(isequal(t.pack(), raw), 'TargetState must re-pack to the exact Python bytes');
end

function golden_target_batch(fixtures)
raw = read_hex(fullfile(fixtures, 'target_batch.golden.hex'), 4096);
e = jsondecode(fileread(fullfile(fixtures, 'target_batch.golden.json')));

b = mrex.contracts.TargetBatch.unpack(raw);
assert(double(b.frame_seq) == e.frame_seq, 'TargetBatch frame_seq mismatch');
assert(double(b.timestamp_ns) == e.timestamp_ns, 'TargetBatch timestamp_ns mismatch');
assert(double(b.valid_count) == e.valid_count, 'TargetBatch valid_count mismatch');
assert(double(b.camera_id) == e.camera_id, 'TargetBatch camera_id mismatch');
assert(numel(b.items) == e.valid_count, 'TargetBatch must expose only valid_count items');

tol = 1e-6;
for k = 1:numel(b.items)
    expected = e.items(k);
    got = b.items(k);
    assert(double(got.instance_id) == expected.instance_id, sprintf('TargetBatch item %d instance_id', k));
    assert(abs(double(got.confidence) - expected.confidence) <= tol, sprintf('TargetBatch item %d confidence', k));
    assert(max(abs(got.xyz - expected.xyz(:).')) <= tol, sprintf('TargetBatch item %d xyz', k));
end
assert(isequal(b.pack(), raw), 'TargetBatch must re-pack to the exact Python bytes');
end

% ------------------------------------------------------------------- helpers

function raw = read_hex(path, expected)
if nargin < 2
    expected = 64;
end
hex = strtrim(fileread(path));
raw = uint8(sscanf(hex, '%2x')).';
assert(numel(raw) == expected, '%s must describe %d bytes, got %d', path, expected, numel(raw));
end

function assert_equal(actual, expected, label)
if ~isequal(actual, expected)
    error('mrex:contracts:roundtripFailed', '%s did not survive pack/unpack', label);
end
end
