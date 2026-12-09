classdef ToolState
    %TOOLSTATE Axisymmetric tool state (tip point + unit axis), 64 B little-endian.
    %
    %   MATLAB mirror of mrex_contracts.frames.ToolState (contracts 6.2 §2.2).
    %   Offsets:  0 timestamp_ns(uint64) | 8 tip_xyz(float64[3])
    %            32 axis_vec(float64[3]) | 56 seq(uint32) | 60 tool_id(uint8)
    %            61 flags(uint8) | 62 confidence_q16(uint16)
    %
    %   Five-DOF ray geometry: storing the axis drops the redundant roll.

    properties
        timestamp_ns (1,1) uint64 = uint64(0)
        tip_xyz (1,3) double = [0 0 0]
        axis_vec (1,3) double = [0 0 1]
        seq (1,1) uint32 = uint32(0)
        tool_id (1,1) uint8 = uint8(0)
        flags (1,1) uint8 = uint8(0)
        confidence_q16 (1,1) uint16 = uint16(0)
    end

    properties (Constant)
        SIZE = 64
    end

    methods
        function bytes = pack(obj)
            bytes = [ ...
                typecast(uint64(obj.timestamp_ns), 'uint8'), ...
                typecast(double(obj.tip_xyz(:).'), 'uint8'), ...
                typecast(double(obj.axis_vec(:).'), 'uint8'), ...
                typecast(uint32(obj.seq), 'uint8'), ...
                typecast(uint8(obj.tool_id), 'uint8'), ...
                typecast(uint8(obj.flags), 'uint8'), ...
                typecast(uint16(obj.confidence_q16), 'uint8')];
            assert(numel(bytes) == mrex.contracts.ToolState.SIZE, ...
                'mrex:contracts:badFrameSize', ...
                'ToolState packed to %d bytes, expected %d', numel(bytes), mrex.contracts.ToolState.SIZE);
        end

        function s = toStruct(obj)
            s = struct( ...
                'timestamp_ns', obj.timestamp_ns, ...
                'tip_xyz', obj.tip_xyz, ...
                'axis_vec', obj.axis_vec, ...
                'seq', obj.seq, ...
                'tool_id', obj.tool_id, ...
                'flags', obj.flags, ...
                'confidence_q16', obj.confidence_q16);
        end
    end

    methods (Static)
        function obj = unpack(bytes)
            bytes = mrex.contracts.ToolState.buffer(bytes);
            obj = mrex.contracts.ToolState();
            obj.timestamp_ns = typecast(bytes(1:8), 'uint64');
            obj.tip_xyz = typecast(bytes(9:32), 'double');
            obj.axis_vec = typecast(bytes(33:56), 'double');
            obj.seq = typecast(bytes(57:60), 'uint32');
            obj.tool_id = bytes(61);
            obj.flags = bytes(62);
            obj.confidence_q16 = typecast(bytes(63:64), 'uint16');
        end

        function obj = fromStruct(s)
            obj = mrex.contracts.ToolState();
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
            if numel(bytes) ~= mrex.contracts.ToolState.SIZE
                error('mrex:contracts:badFrameSize', ...
                    'ToolState needs exactly %d bytes, got %d', mrex.contracts.ToolState.SIZE, numel(bytes));
            end
        end
    end
end
