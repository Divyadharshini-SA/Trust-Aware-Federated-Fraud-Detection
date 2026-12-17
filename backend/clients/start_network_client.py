import argparse
import os
import sys
import warnings
warnings.filterwarnings("ignore")

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flwr as fl
from backend.clients.bank_client import FlowerBankClient

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trust-FL Standalone gRPC client")
    parser.add_argument("--bank_id", type=int, required=True, help="ID of the simulated bank (1-5)")
    parser.add_argument("--server_address", type=str, default="backend:8080", help="gRPC address of the Flower server")
    args = parser.parse_args()

    print(f"Establishing network connection for simulated Bank {args.bank_id} to Flower server at {args.server_address}...")
    
    # Instantiate client. It will fetch behavior profile and DP parameters automatically.
    # When running decoupled, it connects directly as a standard numpy client.
    client = FlowerBankClient(
        bank_id=args.bank_id,
        epochs=1,
        batch_size=32
    )
    
    fl.client.start_numpy_client(
        server_address=args.server_address,
        client=client
    )
