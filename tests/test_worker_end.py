"""A worker that dies must end the job on screen, and reserved memory is not used memory."""

import multiprocessing
import os

import pytest

from veri_ufku import compat
from veri_ufku.domain.contracts import ComputeBudget
from veri_ufku.jobs.admission import drained


def die(connection):
    connection.send("ilk")
    os._exit(2)


def test_closed_pipe_stops_answering_poll():
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(False)
    process = context.Process(target=die, args=(sender,))
    process.start()
    sender.close()
    process.join(30)
    assert receiver.recv() == "ilk"
    assert receiver.poll(5)  # EOF also answers True, for ever
    with pytest.raises(EOFError):
        receiver.recv()
    receiver = drained(receiver)
    assert not receiver.poll()
    receiver.close()


def reserve(connection):
    import mmap

    from veri_ufku.jobs.limits import apply_process_limits

    apply_process_limits(ComputeBudget(ram_bytes=256 * 1024**2))
    reserved = mmap.mmap(-1, 1024**3, prot=mmap.PROT_READ)
    try:
        bytearray(1024**3)
        used = "verildi"
    except MemoryError:
        used = "durduruldu"
    connection.send(used)
    reserved.close()


@pytest.mark.skipif(compat.WINDOWS, reason="rlimit yalnız Linux")
def test_limit_counts_used_not_reserved_memory():
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(False)
    process = context.Process(target=reserve, args=(sender,))
    process.start()
    sender.close()
    try:
        answer = receiver.recv() if receiver.poll(60) else "yanıt yok"
    except EOFError:
        answer = "durduruldu"
    process.join(30)
    assert answer == "durduruldu"
