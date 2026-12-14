import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aiohttp
from aiohttp import web
import pytest

import app as game


async def recv_until(ws, event, timeout=3):
    async def inner():
        while True:
            msg = await ws.receive_json()
            if msg.get('event') == event:
                return msg['data']
    return await asyncio.wait_for(inner(), timeout)


async def send_event(ws, event, **data):
    await ws.send_json({'event': event, 'data': data})


@pytest.mark.asyncio
async def test_multiplayer_gold_transfer(monkeypatch):
    game.ROOMS.clear()
    game.PLAYER_ROOM.clear()
    app = game.make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    try:
        async with aiohttp.ClientSession() as session:
            teach = await session.ws_connect(url+'/ws')
            a = await session.ws_connect(url+'/ws')
            b = await session.ws_connect(url+'/ws')
            await send_event(teach,'teacher:create')
            created = await recv_until(teach,'teacher:created')
            room_id=created['code']
            assert len(room_id)==6
            await recv_until(teach,'teacher:state')

            await send_event(a,'student:join',code=room_id,name='토끼01')
            joined_a=await recv_until(a,'student:joined')
            await recv_until(a,'student:state')
            await send_event(b,'student:join',code=room_id,name='고양이02')
            joined_b=await recv_until(b,'student:joined')
            await recv_until(b,'student:state')
            assert joined_a['pid'] != joined_b['pid']

            await send_event(teach,'teacher:config',duration=5,mode='classic',level='easy')
            await send_event(teach,'teacher:start')
            await recv_until(teach,'teacher:state')
            async def wait_playing(ws):
                while True:
                    state=await recv_until(ws,'student:state')
                    if state['room']['status']=='running':return state
            state_a=await wait_playing(a)
            assert state_a['room']['status']=='running'
            question=state_a['me']['question']
            assert question['phase']=='question'
            assert 'answer' not in question
            user_a=game.ROOMS[room_id].players[joined_a['pid']]
            qa=game.BY_ID[user_a.current['qid']]
            if qa['kind']=='build':
                selected=[user_a.current['options'].index(piece) for piece in qa['parts']]
                await send_event(a,'student:build',indices=selected,nonce=question['nonce'])
            else:
                answer=qa.get('answer',qa['word'])
                index=user_a.current['options'].index(answer)
                await send_event(a,'student:answer',index=index,nonce=question['nonce'])
            def phase(want):
                pass
            async def until_phase(ws,phase):
                while True:
                    state=await recv_until(ws,'student:state')
                    if state['me']['question'] and state['me']['question']['phase']==phase:return state
            state=await until_phase(a,'chest')
            assert state['me']['correct']==1
            assert state['me']['firstCorrect']==1
            assert state['me']['completed']==1
            monkeypatch.setattr(game,'choose_reward',lambda mode:'steal')
            await send_event(a,'student:chest',index=0)
            target_state=await until_phase(a,'target')
            assert len(target_state['me']['question']['targets'])==1
            await send_event(a,'student:target',targetId=joined_b['pid'])
            final=await until_phase(a,'ready')
            assert final['me']['gold']==240
            p_b=game.ROOMS[room_id].players[joined_b['pid']]
            assert p_b.gold==160
            await send_event(a,'student:target',targetId=joined_b['pid'])
            err=await recv_until(a,'error')
            assert '이미' in err['message']
            assert p_b.gold==160
            await send_event(a,'student:next')
            next_state=await until_phase(a,'question')
            assert next_state['me']['question']['nonce']!=question['nonce']

            # Restart stays connected and teacher can export snapshots.
            await send_event(teach,'teacher:end')
            ended=await recv_until(teach,'teacher:state')
            while ended['status']!='ended':
                ended=await recv_until(teach,'teacher:state')
            assert ended['players'][0]['gold']==240
            await send_event(teach,'teacher:reset')
            reset=await recv_until(teach,'teacher:state')
            while reset['status']!='waiting':
                reset=await recv_until(teach,'teacher:state')
            assert all(p['gold']==200 for p in reset['players'])
            await a.close();await b.close();await teach.close()
    finally:
        await runner.cleanup()


def test_transactions_and_questions():
    room=game.Room(code='111111',teacher_token='abc')
    a=game.Player(pid='A',secret='aa',name='학생1',gold=500)
    b=game.Player(pid='B',secret='bb',name='학생2',gold=100)
    room.players={'A':a,'B':b}
    result=game.apply_reward(room,a,'swap',b)
    assert '맞바꿨어요' in result
    assert (a.gold,b.gold)==(100,500)
    game.apply_reward(room,a,'steal',b)
    assert (a.gold,b.gold)==(200,400)
    a.gold=0
    game.apply_reward(room,a,'lose')
    assert a.gold==0
    assert len(game.QUESTIONS)>=25
    for q in game.QUESTIONS:
        assert q.get('answer',q['word']) in q['options'] if q['kind']!='build' else ''.join(q['parts'])==q['word']


def test_build_security():
    # 재사용한 조각으로 정답을 위조할 수 없는지 확인할 자료.
    for q in game.QUESTIONS:
        if q['kind'] == 'build':
            assert len(q['options']) == 4
            assert len(set(q['options'])) == 4
            assert 2 <= len(q['parts']) <= 3
            assert set(q['parts']).issubset(q['options'])
