from bot import target_weight, rsi, ema

def test_uptrend_gets_weight():
    closes=[100+i*0.3+(1.5 if i%3==0 else -1.0) for i in range(60)]
    w,d=target_weight(closes); assert 0.04<=w<=0.15, (w,d)

def test_downtrend_flat():
    closes=[200-i*0.5 for i in range(60)]
    w,d=target_weight(closes); assert w==0.0

def test_short_history_flat():
    assert target_weight([1,2,3])[0]==0.0

def test_rsi_bounds():
    assert 0<=rsi([100+i for i in range(30)])<=100

if __name__=="__main__":
    test_uptrend_gets_weight(); test_downtrend_flat(); test_short_history_flat(); test_rsi_bounds()
    print("4 tests passed")
