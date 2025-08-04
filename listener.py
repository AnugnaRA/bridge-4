from web3 import Web3
from web3.providers.rpc import HTTPProvider
from web3.middleware import ExtraDataToPOAMiddleware  # Necessary for POA chains
from pathlib import Path
import json
from datetime import datetime
import pandas as pd


def scan_blocks(chain, start_block, end_block, contract_address, eventfile='deposit_logs.csv'):
    """
    chain - string (Either 'bsc' or 'avax')
    start_block - integer first block to scan
    end_block - integer last block to scan
    contract_address - the address of the deployed contract

        This function reads "Deposit" events from the specified contract, 
        and writes information about the events to the file "deposit_logs.csv"
    """
    if chain == 'avax':
        api_url = f"https://api.avax-test.network/ext/bc/C/rpc"  # AVAX C-chain testnet

    if chain == 'bsc':
        api_url = f"https://data-seed-prebsc-1-s1.binance.org:8545/"  # BSC testnet

    if chain in ['avax', 'bsc']:
        w3 = Web3(Web3.HTTPProvider(api_url))
        # inject the poa compatibility middleware to the innermost layer
        w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    else:
        w3 = Web3(Web3.HTTPProvider(api_url))

    DEPOSIT_ABI = json.loads('[ { "anonymous": false, "inputs": [ { "indexed": true, "internalType": "address", "name": "token", "type": "address" }, { "indexed": true, "internalType": "address", "name": "recipient", "type": "address" }, { "indexed": false, "internalType": "uint256", "name": "amount", "type": "uint256" } ], "name": "Deposit", "type": "event" }]')
    contract = w3.eth.contract(address=contract_address, abi=DEPOSIT_ABI)

    arg_filter = {}

    if start_block == "latest":
        start_block = w3.eth.get_block_number()
    if end_block == "latest":
        end_block = w3.eth.get_block_number()

    if end_block < start_block:
        print(f"Error end_block < start_block!")
        print(f"end_block = {end_block}")
        print(f"start_block = {start_block}")

    if start_block == end_block:
        print(f"Scanning block {start_block} on {chain}")
    else:
        print(f"Scanning blocks {start_block} - {end_block} on {chain}")

    # Create list to store all events
    all_events_data = []

    if end_block - start_block < 30:
        event_filter = contract.events.Deposit.create_filter(
            from_block=start_block, to_block=end_block, argument_filters=arg_filter)
        events = event_filter.get_all_entries()
        # print( f"Got {len(events)} entries for block {block_num}" )
        # Process events
        for evt in events:
            event_data = {
                'chain': chain,
                'token': evt.args['token'],
                'recipient': evt.args['recipient'],
                'amount': evt.args['amount'],
                'transactionHash': evt.transactionHash.hex(),
                'address': evt.address
            }
            all_events_data.append(event_data)
    else:
        for block_num in range(start_block, end_block+1):
            event_filter = contract.events.Deposit.create_filter(
                from_block=block_num, to_block=block_num, argument_filters=arg_filter)
            events = event_filter.get_all_entries()
            # print( f"Got {len(events)} entries for block {block_num}" )
            # Process events
            for evt in events:
                event_data = {
                    'chain': chain,
                    'token': evt.args['token'],
                    'recipient': evt.args['recipient'],
                    'amount': evt.args['amount'],
                    'transactionHash': evt.transactionHash.hex(),
                    'address': evt.address
                }
                all_events_data.append(event_data)

    # Create DataFrame and save to CSV
    if all_events_data:
        # Check if file exists
        file_path = Path(eventfile)
        if file_path.exists():
            # Read existing data
            existing_df = pd.read_csv(eventfile)
            # Create new DataFrame with current events
            new_df = pd.DataFrame(all_events_data)
            # Combine DataFrames
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)
            # Save combined data
            combined_df.to_csv(eventfile, index=False)
        else:
            # Create new file
            df = pd.DataFrame(all_events_data)
            df.to_csv(eventfile, index=False)
