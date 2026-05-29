<!-- include start from dhcp/option-v6.xml.i -->
<node name="option">
  <properties>
    <help>DHCPv6 option</help>
  </properties>
  <children>
    #include <include/dhcp/captive-portal.xml.i>
    #include <include/dhcp/domain-search.xml.i>
    #include <include/name-server-ipv6.xml.i>
    <leafNode name="capwap-controller">
      <properties>
        <help>IP address of CAPWAP access controller (Option 52)</help>
        <valueHelp>
          <format>ipv6</format>
          <description>CAPWAP AC controller</description>
        </valueHelp>
        <constraint>
          <validator name="ipv6-address"/>
        </constraint>
      </properties>
    </leafNode>
    <leafNode name="nis-domain">
      <properties>
        <help>NIS domain name for client to use</help>
        <constraint>
          #include <include/constraint/alpha-numeric-hyphen-underscore-dot.xml.i>
        </constraint>
        <constraintErrorMessage>Invalid NIS domain name</constraintErrorMessage>
      </properties>
    </leafNode>
    <leafNode name="nis-server">
      <properties>
        <help>IPv6 address of a NIS Server</help>
        <valueHelp>
          <format>ipv6</format>
          <description>IPv6 address of NIS server</description>
        </valueHelp>
        <constraint>
          <validator name="ipv6-address"/>
        </constraint>
        <multi/>
      </properties>
    </leafNode>
    <leafNode name="nisplus-domain">
      <properties>
        <help>NIS+ domain name for client to use</help>
        <constraint>
          #include <include/constraint/alpha-numeric-hyphen-underscore-dot.xml.i>
        </constraint>
        <constraintErrorMessage>Invalid NIS+ domain name. May only contain letters, numbers and .-_</constraintErrorMessage>
      </properties>
    </leafNode>
    <leafNode name="nisplus-server">
      <properties>
        <help>IPv6 address of a NIS+ Server</help>
        <valueHelp>
          <format>ipv6</format>
          <description>IPv6 address of NIS+ server</description>
        </valueHelp>
        <constraint>
          <validator name="ipv6-address"/>
        </constraint>
        <multi/>
      </properties>
    </leafNode>
    <leafNode name="sip-server">
      <properties>
        <help>IPv6 address of SIP server</help>
        <valueHelp>
          <format>ipv6</format>
          <description>IPv6 address of SIP server</description>
        </valueHelp>
        <valueHelp>
          <format>hostname</format>
          <description>FQDN of SIP server</description>
        </valueHelp>
        <constraint>
          <validator name="ipv6-address"/>
          <validator name="fqdn"/>
        </constraint>
        <multi/>
      </properties>
    </leafNode>
    <leafNode name="sntp-server">
      <properties>
        <help>IPv6 address of an SNTP server for client to use</help>
        <constraint>
          <validator name="ipv6-address"/>
        </constraint>
        <multi/>
      </properties>
    </leafNode>
    <leafNode name="info-refresh-time">
      <properties>
      <help>Time (in seconds) that stateless clients should wait between refreshing the information they were given</help>
      <valueHelp>
        <format>u32:1-4294967295</format>
        <description>DHCPv6 information refresh time</description>
      </valueHelp>
      <constraint>
        <validator name="numeric" argument="--range 1-4294967295"/>
      </constraint>
      </properties>
    </leafNode>
    <leafNode name="time-zone">
      <properties>
        <help>Time zone to send to clients. Uses RFC4833 options 41 and 42</help>
        <completionHelp>
          <script>timedatectl list-timezones</script>
        </completionHelp>
        <constraint>
          <validator name="timezone" argument="--validate"/>
        </constraint>
      </properties>
    </leafNode>
    <node name="vendor-option">
      <properties>
        <help>Vendor Specific Options</help>
      </properties>
      <children>
        <node name="cisco">
          <properties>
            <help>Cisco specific parameters</help>
          </properties>
          <children>
            <leafNode name="tftp-server">
              <properties>
                <help>TFTP server name</help>
                <valueHelp>
                  <format>ipv6</format>
                  <description>TFTP server IPv6 address</description>
                </valueHelp>
                <constraint>
                  <validator name="ipv6-address"/>
                </constraint>
                <multi/>
              </properties>
            </leafNode>
          </children>
        </node>
        <tagNode name="custom">
          <properties>
            <help>Custom vendor-specific information enterprise number</help>
            <valueHelp>
              <format>u32:1-4294967295</format>
              <description>DHCPv6 enterprise number</description>
            </valueHelp>
            <constraint>
              <validator name="numeric" argument="--range 1-4294967295"/>
            </constraint>
            <constraintErrorMessage>Enterprise number must be between 1 and 4294967295</constraintErrorMessage>
          </properties>
          <children>
            <tagNode name="sub-option">
              <properties>
                <help>Vendor-specific sub-option code</help>
                <valueHelp>
                  <format>u32:1-65535</format>
                  <description>DHCPv6 vendor-specific sub-option code</description>
                </valueHelp>
                <constraint>
                  <validator name="numeric" argument="--range 1-65535"/>
                </constraint>
                <constraintErrorMessage>Sub-option code must be between 1 and 65535</constraintErrorMessage>
              </properties>
              <children>
                <leafNode name="type">
                  <properties>
                    <help>DHCPv6 option data type</help>
                    <completionHelp>
                      <list>binary boolean empty fqdn int8 int16 int32 ipv4-address ipv6-address ipv6-prefix string uint8 uint16 uint32</list>
                    </completionHelp>
                    <constraint>
                      <regex>(binary|boolean|empty|fqdn|int8|int16|int32|ipv4-address|ipv6-address|ipv6-prefix|string|uint8|uint16|uint32)</regex>
                    </constraint>
                    <constraintErrorMessage>Invalid DHCPv6 option data type</constraintErrorMessage>
                  </properties>
                </leafNode>
                <leafNode name="value">
                  <properties>
                    <help>Vendor-specific sub-option value</help>
                    <valueHelp>
                      <format>txt</format>
                      <description>Value in the format expected by the selected Kea option type</description>
                    </valueHelp>
                  </properties>
                </leafNode>
                <leafNode name="always-send">
                  <properties>
                    <help>Always send this vendor-specific sub-option</help>
                    <valueless/>
                  </properties>
                </leafNode>
              </children>
            </tagNode>
          </children>
        </tagNode>
      </children>
    </node>
  </children>
</node>
<!-- include end -->
