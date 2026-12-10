classdef TargetState
    %TARGETSTATE One detected target, 64 B little-endian.
    %
    %   MATLAB mirror of mrex_contracts.frames.TargetState (contracts 6.2 §2.2).
    %   Offsets:  0 timestamp_ns(uint64) | 8 xyz(float64[3])
    %            32 quat_xyzw(float32[4]) | 48 length_mm(float32)
    %            52 width_mm(float32) | 56 confidence(float32)
    %            60 instance_id(uint16) | 62 class_id(uint8) | 63 flags(uint8)
    %
    %   quat_xyzw also encodes a 2D OBB's in-plane yaw, so the field serves a
    %   future 3D pose estimate unchanged.

    properties
        timestamp_ns (1,1) uint64 = uint64(0)
        xyz (1,3) double = [0 0 0]
        quat_xyzw (1,4) single = single([0 0 0 1])
        length_mm (1,1) single = single(0)
        width_mm (1,1) single = single(0)
        confidence (1,1) single = single(0)
        instance_id (1,1) uint16 = uint16(0)
        class_id (1,1) uint8 = uint8(0)
        flags (1,1) uint8 = uint8(0)
    end

    properties (Constant)
        SIZE = 64
    end

    methods
        function bytes = pack(obj)
            bytes = [ ...
                typecast(uint64(obj.timestamp_ns), 'uint8'), ...
                typecast(double(obj.xyz(:).'), 'uint8'), ...
                typecast(single(obj.quat_xyzw(:).'), 'uint8'), ...
                typecast(single(obj.length_mm), 'uint8'), ...
                typecast(single(obj.width_mm), 'uint8'), ...
                typecast(single(obj.confidence), 'uint8'), ...
                typecast(uint16(obj.instance_id), 'uint8'), ...
                typecast(uint8(obj.class_id), 'uint8'), ...
                typecast(uint8(obj.flags), 'uint8')];
            assert(numel(bytes) == mrex.contracts.TargetState.SIZE, ...
                'mrex:contracts:badFrameSize', ...
                'TargetState packed to %d bytes, expected %d', ...
                numel(bytes), mrex.contracts.TargetState.SIZE);
        end

        function s = toStruct(obj)
            s = struct( ...
                'timestamp_ns', obj.timestamp_ns, ...
                'xyz', obj.xyz, ...
                'quat_xyzw', obj.quat_xyzw, ...
                'length_mm', obj.length_mm, ...
                'width_mm', obj.width_mm, ...
                'confidence', obj.confidence, ...
                'instance_id', obj.instance_id, ...
                'class_id', obj.class_id, ...
                'flags', obj.flags);
        end
    end

    methods (Static)
        function obj = unpack(bytes)
            bytes = mrex.contracts.TargetState.buffer(bytes);
            obj = mrex.contracts.TargetState();
            obj.timestamp_ns = typecast(bytes(1:8), 'uint64');
            obj.xyz = typecast(bytes(9:32), 'double');
            obj.quat_xyzw = typecast(bytes(33:48), 'single');
            obj.length_mm = typecast(bytes(49:52), 'single');
            obj.width_mm = typecast(bytes(53:56), 'single');
            obj.confidence = typecast(bytes(57:60), 'single');
            obj.instance_id = typecast(bytes(61:62), 'uint16');
            obj.class_id = bytes(63);
            obj.flags = bytes(64);
        end

        function obj = fromStruct(s)
            obj = mrex.contracts.TargetState();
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
            if numel(bytes) ~= mrex.contracts.TargetState.SIZE
                error('mrex:contracts:badFrameSize', ...
                    'TargetState needs exactly %d bytes, got %d', ...
                    mrex.contracts.TargetState.SIZE, numel(bytes));
            end
        end
    end
end
