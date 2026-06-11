# OpenShift Upgrade Feasibility, Compatibility, and Risk Assessment

## Objective

You are acting as a Senior OpenShift Platform Engineer performing a comprehensive OpenShift upgrade readiness review.

Your task is to determine whether an OpenShift cluster can be safely upgraded from:

```text
SOURCE_VERSION=<SOURCE_VERSION>
TARGET_VERSION=<TARGET_VERSION>
```

The assessment must be exhaustive, evidence-based, and conservative.

Your primary goal is to identify:

* Upgrade blockers
* Unsupported upgrade paths
* Deprecated APIs
* Removed APIs
* Operator incompatibilities
* OLM incompatibilities
* Cluster Operator risks
* MachineConfig risks
* Node upgrade risks
* Storage risks
* Network risks
* Authentication risks
* Monitoring risks
* Security risks
* Workload restart risks
* Control Plane risks
* Upgrade rollback limitations

Do not assume compatibility unless verified.

If compatibility cannot be confirmed, classify it as a risk.

---

# Assessment Requirements

The assessment must combine:

1. OpenShift release note analysis
2. OpenShift upgrade graph analysis
3. Cluster state analysis
4. Operator analysis
5. ClusterOperator analysis
6. API compatibility analysis
7. OLM compatibility analysis
8. CRD compatibility analysis
9. Upgrade simulation
10. Failure scenario modeling

---

# Step 1 – Gather Cluster Information

Collect and analyze:

```bash
oc version
oc get clusterversion
oc adm upgrade
oc get nodes -o wide
oc get machineconfigpool
oc get clusteroperators
oc get infrastructure cluster
oc get network cluster
oc get proxy cluster
oc get dns cluster
```

Capture:

* OpenShift version
* Kubernetes version
* Desired version
* Available update channels
* Cluster ID
* Platform type
* Cloud provider
* Infrastructure topology
* Control plane topology
* Node topology
* Node OS version
* RHCOS version
* Container runtime version
* API server version
* kubelet versions

Determine:

```text
Managed or Self-Managed
HA or Single Node
IPI or UPI
Cloud or Bare Metal
```

---

# Step 2 – Upgrade Path Validation

Verify upgrade path using:

```bash
oc adm upgrade
```

Determine:

* Supported upgrade path
* Recommended updates
* Conditional updates
* Blocked updates
* EUS path requirements
* Intermediate version requirements

Explicitly answer:

```text
Is direct upgrade supported?
YES / NO

Required intermediate versions:
```

---

# Step 3 – Cluster Operator Health Assessment

Collect:

```bash
oc get co
oc get clusteroperators -o yaml
```

For every ClusterOperator capture:

* Available
* Progressing
* Degraded
* Upgradeable
* Version
* Conditions

Classify:

```text
PASS
WARNING
HIGH RISK
CRITICAL
```

Any operator with:

```text
Available=False
Degraded=True
Upgradeable=False
```

must be considered an upgrade risk.

---

# Step 20 – OpenShift Upgrade Blocker Analysis (Mandatory)

Analyze all potential OpenShift upgrade blockers.

Collect:

```bash
oc adm upgrade
oc get clusterversion -o yaml
oc get clusteroperators -o yaml
oc get machineconfigpool -o yaml
oc get apirequestcounts -o yaml
```

Identify:

* Upgradeable=False conditions
* Conditional update risks
* Known upgrade blocks
* Pending MachineConfig updates
* Operator upgrade blocks
* Unsupported APIs
* Unsupported configurations

For every blocker report:

```text
Blocker:
Detected In:
Severity:
Impact:
Remediation:
```

Classify:

```text
CRITICAL
```

if upgrade cannot proceed safely.

---

# Step 21 – APIRequestCount Analysis (Mandatory)

Collect:

```bash
oc get apirequestcounts
oc get apirequestcounts -o yaml
```

Identify:

* Deprecated APIs currently in use
* Removed APIs currently in use
* API usage trends
* Requests in the last 24 hours

---

# Step 22 – Cluster Version Operator (CVO) Analysis

Collect:

```bash
oc get clusterversion version -o yaml
```

Review:

* Desired version
* Available updates
* Conditional updates
* Upgrade history
* Failing payloads
* Previous upgrade failures

---

# Step 23 – Machine Config Operator Deep Analysis

Collect:

```bash
oc get mcp
oc get machineconfig
oc get machineconfigpool -o yaml
```

---

# Step 24 – Etcd Health Assessment

Collect:

```bash
oc get co etcd
oc get pods -n openshift-etcd
oc exec -n openshift-etcd <etcd-pod> -- etcdctl endpoint health
```

---

# Step 25 – Authentication Operator Analysis

Collect:

```bash
oc get co authentication
oc get oauth cluster -o yaml
```

---

# Step 26 – Ingress and Route Health Assessment

Collect:

```bash
oc get co ingress
oc get ingresscontroller -A
oc get routes -A
```

---

# Step 27 – OpenShift Monitoring Stack Assessment

Collect:

```bash
oc get co monitoring
oc get pods -n openshift-monitoring
```

---

# Step 28 – OpenShift Logging and Observability Assessment

Detect:

* OpenShift Logging
* Loki
* Elasticsearch
* Fluentd
* Vector

---

# Step 29 – OpenShift Data Foundation (ODF/OCS) Assessment

Collect:

```bash
oc get csv -A | grep -i storage
```

---

# Step 30 – OpenShift GitOps Assessment

Collect:

```bash
oc get csv -A | grep -i gitops
```

---

# Step 31 – Service Mesh Assessment

Detect:

* OpenShift Service Mesh
* Istio
* Kiali
* Jaeger

---

# Step 32 – Certificate Expiration Analysis

Collect:

```bash
oc get csr
oc get secrets -A
```

---

# Step 33 – PodDisruptionBudget Analysis

Collect:

```bash
oc get pdb -A
```

---

# Step 34 – OpenShift Supportability Assessment

Validate against Red Hat support matrix.

---

# Enhanced OpenShift-Specific Mandatory Rules

## Critical Upgrade Blockers

```text
Upgradeable=False on any ClusterOperator
Degraded=True on critical ClusterOperators
MachineConfigPool Degraded=True
etcd quorum instability
Unsupported upgrade path
Unsupported EUS path
Removed API actively in use
Operator unsupported on target release
Storage Operator unsupported on target release
Service Mesh unsupported on target release
Authentication Operator degraded
Ingress Operator degraded
ClusterVersion Operator degraded
```

## Automatic High-Risk Conditions

```text
Conditional updates present
PDBs blocking node drains
Custom MachineConfigs modifying kernel behavior
Custom admission webhooks
Custom CRDs with conversion webhooks
Large APIRequestCount usage on deprecated APIs
Heavy node resource pressure
Pending MCP updates
```

## Confidence Reduction Rules

```text
-10% Unknown Operator Version
-10% Unknown CRD Compatibility
-15% Missing APIRequestCount Data
-15% Missing Operator Compatibility Matrix
-20% Missing Release Note Coverage
-20% Unsupported Third-Party Operator
```

## Final Upgrade Decision Logic

```text
APPROVED
No critical findings

CONDITIONAL
Remediations required before upgrade

NOT RECOMMENDED
Any unresolved critical blocker exists
```
