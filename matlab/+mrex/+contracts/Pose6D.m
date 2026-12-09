classdef Pose6D
    %POSE6D 6-DOF rigid-body pose frame, 64 B little-endian.
    %
    %   MATLAB mirror of mrex_contracts.frames.Pose6D (contracts 6.2 §2.2).
    %   Offsets:  0 timestamp_ns(uint64) | 8 xyz(float64[3]) | 32 quat_xyzw(float32[4])
    %            48 seq(uint32) | 52 reproj_error_px(float32) | 56 body_id(uint16)
    %            58 flags(uint16) | 60 reserved(uint8[4])
    %
    %   Units: mm. Quaternion order is xyzw, matching the wire format.

    properties
        timestamp_ns (1,1) uint64 = uint64(0)
        xyz (1,3) double = [0 0 0]
        quat_xyzw (1,4) single = single([0 0 0 1])
        seq (1,1) uint32 = uint32(0)
        reproj_error_px (1,1) single = single(0)
        body_id (1,1) uint16 = uint16(0)
        flags (1,1) uint16 = uint16(0)
        reserved (1,4) uint8 = zeros(1, 4, 'uint8')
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
                typecast(uint32(obj.seq), 'uint8'), ...
                typecast(single(obj.reproj_error_px), 'uint8'), ...
                typecast(uint16(obj.body_id), 'uint8'), ...
                typecast(uint16(obj.flags), 'uint8'), ...
                uint8(obj.reserved(:).')];
            assert(numel(bytes) == mrex.contracts.Pose6D.SIZE, ...
                'mrex:contracts:badFrameSize', ...
                'Pose6D packed to %d bytes, expected %d', numel(bytes), mrex.contracts.Pose6D.SIZE);
        end

        function s = toStruct(obj)
            s = struct( ...
                'timestamp_ns', obj.timestamp_ns, ...
                'xyz', obj.xyz, ...
                'quat_xyzw', obj.quat_xyzw, ...
                'seq', obj.seq, ...
                'reproj_error_px', obj.reproj_error_px, ...
                'body_id', obj.body_id, ...
                'flags', obj.flags, ...
                'reserved', obj.reserved);
        end
    end

    methods (Static)
        function obj = unpack(bytes)
            bytes = mrex.contracts.Pose6D.buffer(bytes);
            obj = mrex.contracts.Pose6D();
            obj.timestamp_ns = typecast(bytes(1:8), 'uint64');
            obj.xyz = typecast(bytes(9:32), 'double');
            obj.quat_xyzw = typecast(bytes(33:48), 'single');
            obj.seq = typecast(bytes(49:52), 'uint32');
            obj.reproj_error_px = typecast(bytes(53:56), 'single');
            obj.body_id = typecast(bytes(57:58), 'uint16');
            obj.flags = typecast(bytes(59:60), 'uint16');
            obj.reserved = bytes(61:64);
        end

        function obj = fromStruct(s)
            obj = mrex.contracts.Pose6D();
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
            if numel(bytes) ~= mrex.contracts.Pose6D.SIZE
                error('mrex:contracts:badFrameSize', ...
                    'Pose6D needs exactly %d bytes, got %d', mrex.contracts.Pose6D.SIZE, numel(bytes));
            end
        end
    end
end
