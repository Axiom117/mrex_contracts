classdef ManipulatorState
    %MANIPULATORSTATE Executor feedback frame, 64 B little-endian.
    %
    %   MATLAB mirror of mrex_contracts.frames.ManipulatorState (contracts 6.2 §2.2).
    %   Offsets:  0 timestamp_ns(uint64) | 8 joint_positions(float64[6])
    %            56 seq(uint32) | 60 device_id(uint16) | 62 state_flags(uint16)
    %
    %   joint_positions is mm or rad depending on device_id, zero-padded to 6 axes.

    properties
        timestamp_ns (1,1) uint64 = uint64(0)
        joint_positions (1,6) double = zeros(1, 6)
        seq (1,1) uint32 = uint32(0)
        device_id (1,1) uint16 = uint16(0)
        state_flags (1,1) uint16 = uint16(0)
    end

    properties (Constant)
        SIZE = 64
    end

    methods
        function bytes = pack(obj)
            bytes = [ ...
                typecast(uint64(obj.timestamp_ns), 'uint8'), ...
                typecast(double(obj.joint_positions(:).'), 'uint8'), ...
                typecast(uint32(obj.seq), 'uint8'), ...
                typecast(uint16(obj.device_id), 'uint8'), ...
                typecast(uint16(obj.state_flags), 'uint8')];
            assert(numel(bytes) == mrex.contracts.ManipulatorState.SIZE, ...
                'mrex:contracts:badFrameSize', ...
                'ManipulatorState packed to %d bytes, expected %d', ...
                numel(bytes), mrex.contracts.ManipulatorState.SIZE);
        end

        function s = toStruct(obj)
            s = struct( ...
                'timestamp_ns', obj.timestamp_ns, ...
                'joint_positions', obj.joint_positions, ...
                'seq', obj.seq, ...
                'device_id', obj.device_id, ...
                'state_flags', obj.state_flags);
        end
    end

    methods (Static)
        function obj = unpack(bytes)
            bytes = mrex.contracts.ManipulatorState.buffer(bytes);
            obj = mrex.contracts.ManipulatorState();
            obj.timestamp_ns = typecast(bytes(1:8), 'uint64');
            obj.joint_positions = typecast(bytes(9:56), 'double');
            obj.seq = typecast(bytes(57:60), 'uint32');
            obj.device_id = typecast(bytes(61:62), 'uint16');
            obj.state_flags = typecast(bytes(63:64), 'uint16');
        end

        function obj = fromStruct(s)
            obj = mrex.contracts.ManipulatorState();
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
            if numel(bytes) ~= mrex.contracts.ManipulatorState.SIZE
                error('mrex:contracts:badFrameSize', ...
                    'ManipulatorState needs exactly %d bytes, got %d', ...
                    mrex.contracts.ManipulatorState.SIZE, numel(bytes));
            end
        end
    end
end
