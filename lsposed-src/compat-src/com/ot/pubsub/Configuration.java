package com.ot.pubsub;

/** Minimal OneTrack PubSub configuration stub for Xiaomi Account on AOSP. */
public final class Configuration {
    final String appId;
    final String channel;
    final boolean international;
    final String privateKeyId;
    final String projectId;

    Configuration(Builder b) {
        this.appId = b.appId;
        this.channel = b.channel;
        this.international = b.international;
        this.privateKeyId = b.privateKeyId;
        this.projectId = b.projectId;
    }

    public static final class Builder {
        String appId;
        String channel;
        boolean international;
        String privateKeyId;
        String projectId;

        public Builder() {}
        public Builder setAppId(String v) { this.appId = v; return this; }
        public Builder setChannel(String v) { this.channel = v; return this; }
        public Builder setInternational(boolean v) { this.international = v; return this; }
        public Builder setPrivateKeyId(String v) { this.privateKeyId = v; return this; }
        public Builder setProjectId(String v) { this.projectId = v; return this; }
        public Configuration build() { return new Configuration(this); }
    }
}
