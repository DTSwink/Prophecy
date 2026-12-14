"""Read a torch.save zip (state dicts of tensors) without torch: numpy arrays out (tools/export_robot.py)."""
import zipfile, pickle, sys, numpy as np, collections
DT = {'FloatStorage': np.float32, 'DoubleStorage': np.float64, 'LongStorage': np.int64, 'IntStorage': np.int32, 'HalfStorage': np.float16, 'BoolStorage': np.bool_, 'ByteStorage': np.uint8}
def load(path):
    z = zipfile.ZipFile(path); root = z.namelist()[0].split('/')[0]
    class Storage:
        def __init__(s, name): s.name = name
    def rebuild_tensor(storage, offset, size, stride, *a):
        dt, key = storage
        buf = np.frombuffer(z.read(f'{root}/data/{key}'), dtype=dt)
        if not size: return buf[offset].copy() if buf.size else np.array([], dt)
        return np.lib.stride_tricks.as_strided(buf[offset:], shape=size, strides=[s * buf.itemsize for s in stride]).copy()
    class U(pickle.Unpickler):
        def find_class(s, mod, name):
            if name == '_rebuild_tensor_v2': return rebuild_tensor
            if name in DT: return name
            if mod == 'collections' and name == 'OrderedDict': return collections.OrderedDict
            if name == '_rebuild_parameter': return lambda data, *a: data
            try: return super().find_class(mod, name)
            except Exception: return lambda *a, **k: (mod, name, a)
        def persistent_load(s, pid):
            _, stype, key, loc, n = pid
            return (DT[stype] if isinstance(stype, str) else np.float32, key)
    return U(z.open(f'{root}/data.pkl')).load()
if __name__ == '__main__':
    d = load(sys.argv[1])
    def walk(o, pre=''):
        if isinstance(o, dict):
            for k, v in o.items(): walk(v, pre + str(k) + '.')
        elif isinstance(o, np.ndarray): print(pre[:-1], o.shape, o.dtype)
        else: print(pre[:-1], type(o).__name__, str(o)[:80])
    walk(d)
