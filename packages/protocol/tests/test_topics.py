from gateos_protocol.topics import TopicBuilder


def test_topic_builder() -> None:
    t = TopicBuilder("gateos")
    assert t.commands("sim-1") == "gateos/devices/sim-1/commands"
    assert t.parse_device_id("gateos/devices/sim-1/telemetry") == "sim-1"
