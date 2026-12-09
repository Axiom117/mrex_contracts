classdef TrajectoryPoint
    %TRAJECTORYPOINT Streamed setpoint on the HAL channel, 64 B little-endian.
    %
    %   MATLAB mirror of mrex_contracts.frames.TrajectoryPoint (contracts 6.2 §2.2).
    %   Offsets:  0 point_id(uint32) | 4 mode(uint8) | 5 override_flag(uint8)
    %            6 reserved0(uint16) | 8 feedforward_dt_ms(float32)
    %           12 reserved1(uint32) | 16 target_values(float64[6])
    %
    %   The two reserved slots keep target_values 8-byte aligned so the payload
    %   can be typecast straight into a double array.
    %   mode: 0 joint-space PTP | 1 cartesian pseudo-CP streaming | 2 macro-micro focus.

    properties
        point_id (1,1) uint32 = uint32(0)
        mode (1,1) uint8 = uint8(0)
        override_flag (1,1) logical = false
        feedforward_dt_ms (1,1) single = single(0)
        target_values (1,6) double = zeros(1, 6)
        reserved0 (1,1) uint16 = uint16(0)
        reserved1 (1,1) uint32 = uint32(0)
    end

    properties (Constant)
        SIZE = 64

        MODE_JOINT_PTP = 0
        MODE_CARTESIAN_STREAM = 1
        MODE_MACRO_MICRO_FOCUS = 2
    end

    methods
        function bytes = pack(obj)
            bytes = [ ...
                typecast(uint32(obj.point_id), 'uint8'), ...
                typecast(uint8(obj.mode), 'uint8'), ...
                typecast(uint8(obj.override_flag), 'uint8'), ...
                typecast(uint16(obj.reserved0), 'uint8'), ...
                typecast(single(obj.feedforward_dt_ms), 'uint8'), ...
                typecast(uint32(obj.reserved1), 'uint8'), ...
                typecast(double(obj.target_values(:).'), 'uint8')];
            assert(numel(bytes) == mrex.contracts.TrajectoryPoint.SIZE, ...
                'mrex:contracts:badFrameSize', ...
                'TrajectoryPoint packed to %d bytes, expected %d', ...
                numel(bytes), mrex.contracts.TrajectoryPoint.SIZE);
        end

        function s = toStruct(obj)
            s = struct( ...
                'point_id', obj.point_id, ...
                'mode', obj.mode, ...
                'override_flag', obj.override_flag, ...
                'feedforward_dt_ms', obj.feedforward_dt_ms, ...
                'target_values', obj.target_values, ...
                'reserved0', obj.reserved0, ...
                'reserved1', obj.reserved1);
        end
    end

    methods (Static)
        function obj = unpack(bytes)
            bytes = mrex.contracts.TrajectoryPoint.buffer(bytes);
            obj = mrex.contracts.TrajectoryPoint();
            obj.point_id = typecast(bytes(1:4), 'uint32');
            obj.mode = bytes(5);
            obj.override_flag = logical(bytes(6));
            obj.reserved0 = typecast(bytes(7:8), 'uint16');
            obj.feedforward_dt_ms = typecast(bytes(9:12), 'single');
            obj.reserved1 = typecast(bytes(13:16), 'uint32');
            obj.target_values = typecast(bytes(17:64), 'double');
        end

        function obj = fromStruct(s)
            obj = mrex.contracts.TrajectoryPoint();
            for f = fieldnames(obj.toStruct()).'
                if isfield(s, f{1})
                    obj.(f{1}) = s.(f{1});
                end
            end
        end
    end

    methods (Static, Access = private)
        function bytes = buffer(bytes)
            validateattributes(bytes, {'uint8'}, {'vector'});
            bytes = reshape(bytes, 1, []);
            if numel(bytes) ~= mrex.contracts.TrajectoryPoint.SIZE
                error('mrex:contracts:badFrameSize', ...
                    'TrajectoryPoint needs exactly %d bytes, got %d', ...
                    mrex.contracts.TrajectoryPoint.SIZE, numel(bytes));
            end
        end
    end
end
