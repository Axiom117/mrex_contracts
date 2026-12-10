classdef TargetBatch
    %TARGETBATCH One OS page of detected targets: 64 B header + 63 x 64 B slots.
    %
    %   MATLAB mirror of mrex_contracts.frames.TargetBatch (contracts 6.2 §2.2).
    %   Header offsets:  0 frame_seq(uint64) | 8 timestamp_ns(uint64)
    %                   16 valid_count(uint16) | 18 camera_id(uint16)
    %                   20 reserved(uint8[44])
    %   Payload:          64 + k*64 .. 127 + k*64, one TargetState per slot
    %
    %   valid_count is derived from numel(items), so the header and the payload
    %   cannot disagree. Unused slots are zero-filled on pack.

    properties
        frame_seq (1,1) uint64 = uint64(0)
        timestamp_ns (1,1) uint64 = uint64(0)
        camera_id (1,1) uint16 = uint16(0)
        reserved (1,44) uint8 = zeros(1, 44, 'uint8')
        items = mrex.contracts.TargetState.empty(1, 0)
    end

    properties (Dependent)
        valid_count
    end

    properties (Constant)
        SIZE = 4096
        HEADER_SIZE = 64
        MAX_ITEMS = 63
    end

    methods
        function v = get.valid_count(obj)
            v = uint16(numel(obj.items));
        end

        function bytes = pack(obj)
            n = numel(obj.items);
            assert(n <= mrex.contracts.TargetBatch.MAX_ITEMS, ...
                'mrex:contracts:tooManyTargets', ...
                'TargetBatch holds at most %d targets, got %d', ...
                mrex.contracts.TargetBatch.MAX_ITEMS, n);
            assert(numel(obj.reserved) == 44, ...
                'mrex:contracts:badReserved', ...
                'TargetBatch.reserved must be exactly 44 bytes');

            payload = zeros(1, mrex.contracts.TargetBatch.SIZE - mrex.contracts.TargetBatch.HEADER_SIZE, 'uint8');
            for k = 1:n
                payload((k - 1) * 64 + 1 : k * 64) = obj.items(k).pack();
            end

            bytes = [ ...
                typecast(uint64(obj.frame_seq), 'uint8'), ...
                typecast(uint64(obj.timestamp_ns), 'uint8'), ...
                typecast(uint16(n), 'uint8'), ...
                typecast(uint16(obj.camera_id), 'uint8'), ...
                uint8(obj.reserved(:).'), ...
                payload];
            assert(numel(bytes) == mrex.contracts.TargetBatch.SIZE, ...
                'mrex:contracts:badFrameSize', ...
                'TargetBatch packed to %d bytes, expected %d', ...
                numel(bytes), mrex.contracts.TargetBatch.SIZE);
        end

        function s = toStruct(obj)
            s = struct( ...
                'frame_seq', obj.frame_seq, ...
                'timestamp_ns', obj.timestamp_ns, ...
                'valid_count', obj.valid_count, ...
                'camera_id', obj.camera_id, ...
                'reserved', obj.reserved, ...
                'items', obj.items);
        end
    end

    methods (Static)
        function obj = unpack(bytes)
            bytes = mrex.contracts.TargetBatch.buffer(bytes);
            obj = mrex.contracts.TargetBatch();
            obj.frame_seq = typecast(bytes(1:8), 'uint64');
            obj.timestamp_ns = typecast(bytes(9:16), 'uint64');
            count = double(typecast(bytes(17:18), 'uint16'));
            obj.camera_id = typecast(bytes(19:20), 'uint16');
            obj.reserved = bytes(21:64);

            if count > mrex.contracts.TargetBatch.MAX_ITEMS
                error('mrex:contracts:badValidCount', ...
                    'TargetBatch declares valid_count=%d, but the frame holds %d', ...
                    count, mrex.contracts.TargetBatch.MAX_ITEMS);
            end

            items = mrex.contracts.TargetState.empty(1, 0);
            for k = 1:count
                offset = mrex.contracts.TargetBatch.HEADER_SIZE + (k - 1) * 64;
                items(k) = mrex.contracts.TargetState.unpack(bytes(offset + 1 : offset + 64));
            end
            obj.items = items;
        end

        function obj = fromStruct(s)
            obj = mrex.contracts.TargetBatch();
            for f = {'frame_seq', 'timestamp_ns', 'camera_id', 'reserved', 'items'}.'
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
            if numel(bytes) ~= mrex.contracts.TargetBatch.SIZE
                error('mrex:contracts:badFrameSize', ...
                    'TargetBatch needs exactly %d bytes, got %d', ...
                    mrex.contracts.TargetBatch.SIZE, numel(bytes));
            end
        end
    end
end
