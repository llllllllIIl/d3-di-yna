"""Bounded TCP forwarding for the D3 and the optional setup client."""

import asyncio

BUFFER_SIZE = 2048
MAX_SESSIONS = 6
CONNECT_TIMEOUT = 5


async def copy_stream(source, destination, finished):
    try:
        while True:
            data = await source.read(BUFFER_SIZE)
            if not data:
                break
            destination.write(data)
            await destination.drain()
    except OSError:
        # A lost TCP connection ends both directions.
        pass
    finally:
        finished.set()


async def close_stream(writer):
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass


class Relay:
    def __init__(self, address, phone):
        self.address = address
        self.phone = phone
        self.listeners = []
        self.sessions = {}
        self.closing = False

    async def listen(self, port, phone_port, allowed_ip):
        async def accept(client_reader, client_writer):
            peer = client_writer.get_extra_info("peername")
            if self.closing or not peer or peer[0] != allowed_ip or len(self.sessions) >= MAX_SESSIONS:
                await close_stream(client_writer)
                return

            session = asyncio.current_task()
            self.sessions[session] = True
            phone_writer = None
            pumps = []
            try:
                phone_reader, phone_writer = await asyncio.wait_for(
                    asyncio.open_connection(self.phone, phone_port), CONNECT_TIMEOUT
                )
                finished = asyncio.Event()
                pumps.append(asyncio.create_task(copy_stream(client_reader, phone_writer, finished)))
                pumps.append(asyncio.create_task(copy_stream(phone_reader, client_writer, finished)))
                await finished.wait()
            except (OSError, asyncio.TimeoutError) as error:
                print("Phone port", phone_port, "unavailable:", error)
            finally:
                # Shutdown waits for sessions already closing their sockets.
                self.sessions[session] = False
                try:
                    for pump in pumps:
                        pump.cancel()
                    if pumps:
                        await asyncio.gather(*pumps, return_exceptions=True)
                    await close_stream(client_writer)
                    if phone_writer is not None:
                        await close_stream(phone_writer)
                finally:
                    del self.sessions[session]

        listener = await asyncio.start_server(accept, self.address, port, backlog=MAX_SESSIONS)
        self.listeners.append(listener)
        print(self.address, port, "->", self.phone, phone_port, "from", allowed_ip)

    async def close(self):
        self.closing = True
        for listener in self.listeners:
            listener.close()
        sessions = list(self.sessions)
        for session in sessions:
            if self.sessions[session]:
                session.cancel()
        if sessions:
            await asyncio.gather(*sessions, return_exceptions=True)
        for listener in self.listeners:
            await listener.wait_closed()
